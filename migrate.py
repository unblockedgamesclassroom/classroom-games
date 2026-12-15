#!/usr/bin/env python3
"""Migrate browser games from public R2 prefixes into this repository.

For every entry in games-manifest.json the crawler starts at
<prefix_url>index.html and recursively discovers same-prefix files by
parsing HTML attributes, CSS url()/@import, Unity loader config values,
and quoted strings in JS/JSON (and other text) that end in a known
game-file extension.  Files are saved to <out>/<slug>/<relpath> so the
site can iframe /<repo>/<slug>/ once GitHub Pages serves this repo.

Stdlib only.  Gaps (404 references, files the crawler cannot discover
because a game builds filenames at runtime) are reported in report.json
and compared against the expected file/byte counts from the manifest;
they are NOT fatal.  Exit code is nonzero only on hard failure:
unreadable/invalid manifest, unwritable output, or zero files obtained.

Already-present non-empty files are kept (and still parsed for
references) unless --force is given, so re-runs are incremental.
Downloads go to a .part file first and are renamed into place, so a
committed file is never a truncated download.
"""

import argparse
import json
import posixpath
import queue
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# Extensions accepted when found as quoted strings in JS/JSON/text.
KNOWN_EXTS = {
    "html", "htm", "js", "mjs", "css", "json", "wasm", "data",
    "unityweb", "mem", "br", "gz", "png", "jpg", "jpeg", "webp",
    "gif", "svg", "mp3", "ogg", "wav", "m4a", "mp4", "webm",
    "ttf", "otf", "woff", "woff2", "txt", "xml", "bin", "dat",
    "atlas", "skel", "pck", "bundle", "swf", "ico", "cur",
    "manifest", "properties", "lang", "level", "map",
}

# Extensions whose contents are scanned for further references.
PARSE_EXTS = {
    "html", "htm", "css", "js", "mjs", "json", "txt", "xml",
    "manifest", "properties", "lang", "map", "atlas", "level",
}

MAX_PARSE_BYTES = 32 * 1024 * 1024     # don't regex-scan huge blobs
GITHUB_FILE_LIMIT = 100 * 1024 * 1024  # hard push limit per file
GITHUB_FILE_WARN = 50 * 1024 * 1024

USER_AGENT = "classroom-games-migrate/1.0 (+https://unblockedgamesclassroom.github.io)"

# --- reference extraction -------------------------------------------------

ATTR_RE = re.compile(
    r"""(?:src|href|data-src|data-href|poster|action|background|longdesc|cite)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'`=<>]+))""",
    re.IGNORECASE,
)
SRCSET_RE = re.compile(r"""srcset\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.IGNORECASE)
CSS_URL_RE = re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)'"\s]+))\s*\)""", re.IGNORECASE)
CSS_IMPORT_RE = re.compile(r"""@import\s+(?:"([^"]*)"|'([^']*)')""", re.IGNORECASE)
UNITY_KEY_RE = re.compile(
    r"""(dataUrl|frameworkUrl|codeUrl|loaderUrl|streamingAssetsUrl|symbolsUrl|memoryUrl)\s*[:=]\s*(?:"([^"]*)"|'([^']*)')"""
)
# Quoted strings; filtered afterwards by extension.  Covers JS, JSON,
# inline scripts in HTML, Construct/Godot/Unity config blobs, etc.
QUOTED_RE = re.compile(r"""(?:"([^"\\\n]{1,512})"|'([^'\\\n]{1,512})'|`([^`\\$]{1,512})`)""")

SKIP_SCHEMES = ("data:", "blob:", "javascript:", "mailto:", "tel:", "about:", "#")


def ext_of(path):
    name = path.rsplit("/", 1)[-1]
    if "." not in name:
        return ""
    return name.rsplit(".", 1)[-1].lower()


def has_known_ext(path):
    """True for file.txt, file.data.unityweb, file.wasm.br, ..."""
    name = path.rsplit("/", 1)[-1].lower()
    parts = name.split(".")
    return len(parts) > 1 and any(p in KNOWN_EXTS for p in parts[1:])


def extract_refs(text, ext):
    """Return raw reference strings found in a text file."""
    refs = []
    if ext in ("html", "htm", ""):
        for m in ATTR_RE.finditer(text):
            refs.append(next(g for g in m.groups() if g is not None))
        for m in SRCSET_RE.finditer(text):
            value = next(g for g in m.groups() if g is not None)
            for candidate in value.split(","):
                candidate = candidate.strip().split()
                if candidate:
                    refs.append(candidate[0])
    if ext == "css":
        for rx in (CSS_URL_RE, CSS_IMPORT_RE):
            for m in rx.finditer(text):
                refs.append(next(g for g in m.groups() if g is not None))
    # Unity loader config values appear in HTML/JS; always look.
    for m in UNITY_KEY_RE.finditer(text):
        key, value = m.group(1), next(g for g in m.groups()[1:] if g is not None)
        # streamingAssetsUrl names a directory whose contents are only
        # known at runtime; it is not itself a downloadable file.
        if key == "streamingAssetsUrl" and not has_known_ext(value):
            continue
        refs.append(value)
    # Quoted strings with a known game-file extension (JS/JSON/etc.).
    # HTML/CSS attributes were already collected unfiltered above; the
    # extension filter keeps prose strings out.
    for m in QUOTED_RE.finditer(text):
        value = next(g for g in m.groups() if g is not None)
        if has_known_ext(value.split("?")[0].split("#")[0]):
            refs.append(value)
    return refs


# --- URL handling -----------------------------------------------------------

def clean_ref(raw):
    """Normalise a raw reference, or return None if it cannot be a file."""
    if raw is None:
        return None
    ref = raw.strip().strip(",;")
    if not ref or ref.lower().startswith(SKIP_SCHEMES):
        return None
    if "${" in ref or "{{" in ref or "%s" in ref:  # runtime template
        return None
    if " " in ref and "://" not in ref:
        # A quoted prose string, not a path (real spaces arrive %20).
        if "/" not in ref:
            return None
        ref = ref.replace(" ", "%20")
    return ref


def resolve(ref, base_url, prefix_url, slug):
    """Resolve ref against base_url.

    Returns (url, fallback_url).  url is inside the game prefix, or None
    if the reference points outside it.  fallback_url is an alternative
    in-prefix location worth trying if url 404s:

    * a relative ref in a subdirectory file may actually be relative to
      the game root (browsers resolve fetch()/XHR against the page, not
      the script), so the root-relative variant is the fallback;
    * a hardcoded absolute path containing /<slug>/ (e.g. /games/<slug>/..
      while the prefix is /games/mirror/<slug>/..) is remapped into the
      prefix.
    """
    absolute = urllib.parse.urljoin(base_url, ref)
    parts = urllib.parse.urlsplit(absolute)
    prefix = urllib.parse.urlsplit(prefix_url)
    if parts.scheme not in ("http", "https"):
        return None, None
    path = urllib.parse.unquote(parts.path)
    if parts.netloc != prefix.netloc:
        # Cross-host: only salvage if the path clearly embeds this game.
        marker = "/" + slug + "/"
        if marker in path:
            tail = path.split(marker, 1)[1]
            return prefix_url + tail, None
        return None, None
    prefix_path = urllib.parse.unquote(prefix.path)
    if path.startswith(prefix_path):
        rel = path[len(prefix_path):]
        fallback = None
        # Relative ref from a nested file: also try game-root-relative.
        if not ref.startswith(("/", "http://", "https://", "../", "./")):
            root_rel = posixpath.normpath(ref.split("?")[0].split("#")[0])
            root_rel = urllib.parse.unquote(root_rel)
            if root_rel != rel and not root_rel.startswith(".."):
                fallback = prefix_url + root_rel
        return prefix_url + rel, fallback
    # Same host, outside prefix: remap /.../<slug>/<tail> into prefix.
    marker = "/" + slug + "/"
    if marker in path:
        tail = path.split(marker, 1)[1]
        if tail:
            return prefix_url + tail, None
    return None, None


def safe_relpath(url, prefix_url):
    """Relative path of url under prefix, or None if it would escape."""
    prefix_path = urllib.parse.unquote(urllib.parse.urlsplit(prefix_url).path)
    path = urllib.parse.unquote(urllib.parse.urlsplit(url).path)
    if not path.startswith(prefix_path):
        return None
    rel = path[len(prefix_path):]
    rel = rel.replace("\\", "/")
    norm = posixpath.normpath(rel)
    if norm in (".", "") or norm.startswith("../") or norm == ".." or norm.startswith("/"):
        return None
    if any(part in ("", ".", "..") for part in norm.split("/")):
        return None
    return norm


def probe_candidates(relpaths):
    """Extra files to try, only where referenced patterns suggest them.

    No brute forcing: each probe is a sibling implied by a file that was
    actually referenced.
    """
    probes = set()
    have = set(relpaths)
    for rel in relpaths:
        directory, _, name = rel.rpartition("/")
        stem = name.split(".")[0]
        prefix = (directory + "/") if directory else ""
        # Godot export: <name>.pck / .wasm / .js / .audio.worklet.js are
        # siblings; the executable name is built at runtime, so seeing
        # one implies the others.
        if name.endswith((".pck", ".wasm")) or name.endswith(".audio.worklet.js"):
            for sibling in (stem + ".pck", stem + ".wasm", stem + ".js",
                            stem + ".audio.worklet.js", stem + ".side.wasm"):
                if prefix + sibling not in have:
                    probes.add(prefix + sibling)
        # Compressed Unity payloads sometimes also exist uncompressed
        # (and vice versa) when the loader picks by capability.
        if name.endswith((".br", ".gz")):
            bare = rel[: -len(".br")] if name.endswith(".br") else rel[: -len(".gz")]
            if bare not in have and has_known_ext(bare):
                probes.add(bare)
    # Numbered sequences (level1.json, level2.json, ...): fill gaps and
    # extend a little past the highest referenced number, since games
    # often construct later names at runtime.  Bounded, probe 404s are
    # not counted as missing references.
    sequences = {}
    for rel in relpaths:
        m = re.match(r"^(.*?)(\d+)(\.[^.]+)$", rel)
        if m:
            key = (m.group(1), m.group(3), len(m.group(2)))
            sequences.setdefault(key, set()).add(int(m.group(2)))
    for (head, tail, width), numbers in sequences.items():
        if len(numbers) < 2:
            continue
        lo, hi = min(numbers), max(numbers)
        for n in list(range(lo, hi + 1)) + list(range(hi + 1, hi + 6)):
            if n not in numbers:
                probes.add(f"{head}{n:0{width}d}{tail}")
    return sorted(probes - have)


# --- downloading ------------------------------------------------------------

class GameState:
    def __init__(self, entry, out_root):
        self.slug = entry["slug"]
        self.prefix_url = entry["prefix_url"]
        if not self.prefix_url.endswith("/"):
            self.prefix_url += "/"
        self.expected_files = entry.get("expected_files")
        self.expected_bytes = entry.get("expected_bytes")
        self.out_dir = out_root / self.slug
        self.seen = set()            # relpaths queued or done
        self.present = {}            # relpath -> bytes on disk
        self.fetched = 0
        self.skipped_existing = 0
        self.not_found = []          # referenced but 404
        self.probe_not_found = 0
        self.errors = []             # non-404 failures
        self.index_ok = False
        self.lock = threading.Lock()


def fetch(url, dest, timeout, retries):
    """Download url to dest.  Returns (status, nbytes, text_or_None).

    status: "ok", "not_found", or "error: ...".  Text is returned only
    for parseable extensions under the size cap.
    """
    ext = ext_of(dest.name)
    last_error = None
    for attempt in range(retries + 1):
        try:
            request = urllib.request.Request(
                url,
                headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"},
            )
            with urllib.request.urlopen(request, timeout=timeout) as response:
                dest.parent.mkdir(parents=True, exist_ok=True)
                part = dest.with_name(dest.name + ".part")
                total = 0
                chunks = []
                keep = ext in PARSE_EXTS
                with open(part, "wb") as fh:
                    while True:
                        chunk = response.read(256 * 1024)
                        if not chunk:
                            break
                        fh.write(chunk)
                        total += len(chunk)
                        if keep and total <= MAX_PARSE_BYTES:
                            chunks.append(chunk)
                part.replace(dest)
            text = None
            if keep and total <= MAX_PARSE_BYTES:
                text = b"".join(chunks).decode("utf-8", errors="ignore")
            return "ok", total, text
        except urllib.error.HTTPError as exc:
            if exc.code in (404, 410):
                return "not_found", 0, None
            last_error = f"HTTP {exc.code}"
            if exc.code < 500:
                return f"error: {last_error}", 0, None
        except Exception as exc:  # URLError, timeout, reset, ...
            last_error = f"{type(exc).__name__}: {exc}"
        if attempt < retries:
            time.sleep(min(2 ** attempt, 8))
    return f"error: {last_error}", 0, None


def read_existing_text(path):
    if ext_of(path.name) not in PARSE_EXTS:
        return None
    try:
        if path.stat().st_size > MAX_PARSE_BYTES:
            return None
        return path.read_bytes().decode("utf-8", errors="ignore")
    except OSError:
        return None


def process_file(game, rel, fallback_rel, is_probe, args):
    """Fetch (or reuse) one file; return newly discovered relpaths."""
    url = game.prefix_url + urllib.parse.quote(rel)
    dest = game.out_dir.joinpath(*rel.split("/"))
    # Defence in depth: dest must stay inside the game directory.
    if game.out_dir.resolve() not in dest.resolve().parents and dest.resolve() != game.out_dir.resolve():
        with game.lock:
            game.errors.append({"path": rel, "error": "path escape blocked"})
        return []

    text = None
    if dest.is_file() and dest.stat().st_size > 0 and not args.force:
        size = dest.stat().st_size
        with game.lock:
            game.present[rel] = size
            game.skipped_existing += 1
            if rel == "index.html":
                game.index_ok = True
        text = read_existing_text(dest)
    else:
        status, size, text = fetch(url, dest, args.timeout, args.retries)
        if status == "not_found":
            if fallback_rel:
                return [(fallback_rel, None, is_probe)]
            with game.lock:
                if is_probe:
                    game.probe_not_found += 1
                else:
                    game.not_found.append(rel)
            return []
        if status != "ok":
            with game.lock:
                game.errors.append({"path": rel, "error": status})
            return []
        with game.lock:
            game.present[rel] = size
            game.fetched += 1
            if rel == "index.html":
                game.index_ok = True

    if text is None:
        return []
    discovered = []
    base_url = url
    for raw in extract_refs(text, ext_of(rel)):
        ref = clean_ref(raw)
        if ref is None:
            continue
        target, fallback = resolve(ref, base_url, game.prefix_url, game.slug)
        if target is None:
            continue
        target_rel = safe_relpath(target, game.prefix_url)
        if target_rel is None or target_rel.endswith("/"):
            continue
        fallback_rel2 = safe_relpath(fallback, game.prefix_url) if fallback else None
        if fallback_rel2 == target_rel:
            fallback_rel2 = None
        discovered.append((target_rel, fallback_rel2, False))
    return discovered


def crawl(games, args):
    """Breadth-first crawl across all games with a shared thread pool."""
    done_queue = queue.Queue()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = 0

        def submit(game, rel, fallback_rel, is_probe):
            nonlocal pending
            with game.lock:
                if rel in game.seen:
                    return
                game.seen.add(rel)
            future = pool.submit(process_file, game, rel, fallback_rel, is_probe, args)
            future.add_done_callback(lambda f, g=game: done_queue.put((f, g)))
            pending += 1

        def drain():
            nonlocal pending
            while pending:
                future, game = done_queue.get()
                pending -= 1
                try:
                    discovered = future.result()
                except Exception as exc:  # never let one file kill the run
                    with game.lock:
                        game.errors.append({"path": "?", "error": f"crawler: {exc!r}"})
                    continue
                for rel, fallback_rel, is_probe in discovered:
                    submit(game, rel, fallback_rel, is_probe)

        for game in games:
            submit(game, "index.html", None, False)
        drain()

        # Second pass: pattern-based probes (Godot siblings, numbered
        # sequences, uncompressed variants).  Probe files are parsed too,
        # and anything they reference is crawled normally.
        for game in games:
            if not game.index_ok:
                continue
            for rel in probe_candidates(sorted(game.present)):
                submit(game, rel, None, True)
        drain()


def game_report(game):
    downloaded_files = len(game.present)
    downloaded_bytes = sum(game.present.values())
    largest_rel, largest_bytes = (None, 0)
    if game.present:
        largest_rel, largest_bytes = max(game.present.items(), key=lambda kv: kv[1])
    expected_files = game.expected_files
    missing_count = None
    if expected_files is not None:
        missing_count = max(0, expected_files - downloaded_files)
    return {
        "slug": game.slug,
        "prefix_url": game.prefix_url,
        "index_ok": game.index_ok,
        "downloaded_files": downloaded_files,
        "downloaded_bytes": downloaded_bytes,
        "fetched_files": game.fetched,
        "skipped_existing_files": game.skipped_existing,
        "expected_files": expected_files,
        "expected_bytes": game.expected_bytes,
        "missing_count": missing_count,
        "file_count_delta": (downloaded_files - expected_files)
        if expected_files is not None else None,
        "byte_delta": (downloaded_bytes - game.expected_bytes)
        if game.expected_bytes is not None else None,
        "coverage_pct": round(100.0 * downloaded_files / expected_files, 2)
        if expected_files else None,
        "largest_file": largest_rel,
        "largest_file_bytes": largest_bytes,
        "oversized_files": sorted(
            rel for rel, size in game.present.items() if size > GITHUB_FILE_WARN
        ),
        "not_found_refs": sorted(set(game.not_found)),
        "probe_not_found_count": game.probe_not_found,
        "errors": game.errors,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", default="games-manifest.json")
    parser.add_argument("--out", default=".",
                        help="output root; games land in <out>/<slug>/ (default: .)")
    parser.add_argument("--report", default="report.json")
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--only", default="",
                        help="comma-separated slugs to migrate (default: all)")
    parser.add_argument("--force", action="store_true",
                        help="re-download even if a non-empty file exists")
    args = parser.parse_args(argv)

    try:
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        if not isinstance(manifest, list) or not manifest:
            raise ValueError("manifest must be a non-empty JSON list")
        for entry in manifest:
            if not entry.get("slug") or not entry.get("prefix_url"):
                raise ValueError(f"manifest entry missing slug/prefix_url: {entry!r}")
            if "/" in entry["slug"] or entry["slug"] in (".", ".."):
                raise ValueError(f"unsafe slug: {entry['slug']!r}")
    except Exception as exc:
        print(f"HARD FAILURE: cannot load manifest: {exc}", file=sys.stderr)
        return 2

    if args.only:
        wanted = {s.strip() for s in args.only.split(",") if s.strip()}
        manifest = [e for e in manifest if e["slug"] in wanted]
        if not manifest:
            print("HARD FAILURE: --only matched no manifest entries", file=sys.stderr)
            return 2

    out_root = Path(args.out)
    try:
        out_root.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        print(f"HARD FAILURE: output dir not writable: {exc}", file=sys.stderr)
        return 2

    games = [GameState(entry, out_root) for entry in manifest]
    started = time.time()
    crawl(games, args)
    duration = round(time.time() - started, 1)

    reports = [game_report(g) for g in games]
    totals = {
        "games": len(reports),
        "games_index_ok": sum(1 for r in reports if r["index_ok"]),
        "downloaded_files": sum(r["downloaded_files"] for r in reports),
        "downloaded_bytes": sum(r["downloaded_bytes"] for r in reports),
        "expected_files": sum(r["expected_files"] or 0 for r in reports),
        "expected_bytes": sum(r["expected_bytes"] or 0 for r in reports),
        "missing_count": sum(r["missing_count"] or 0 for r in reports),
        "not_found_refs": sum(len(r["not_found_refs"]) for r in reports),
        "errors": sum(len(r["errors"]) for r in reports),
        "largest_file_bytes": max((r["largest_file_bytes"] for r in reports), default=0),
        "duration_seconds": duration,
    }
    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "totals": totals,
        "games": reports,
    }
    Path(args.report).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"games: {totals['games_index_ok']}/{totals['games']} index.html OK")
    print(f"files: {totals['downloaded_files']}/{totals['expected_files']} expected "
          f"({totals['missing_count']} missing by count)")
    print(f"bytes: {totals['downloaded_bytes']}/{totals['expected_bytes']} expected")
    print(f"404 refs: {totals['not_found_refs']}  errors: {totals['errors']}  "
          f"duration: {duration}s")
    incomplete = [r for r in reports if (r["missing_count"] or 0) > 0 or not r["index_ok"]]
    for r in incomplete:
        print(f"  GAP {r['slug']}: {r['downloaded_files']}/{r['expected_files']} files, "
              f"{len(r['not_found_refs'])} 404 refs, index_ok={r['index_ok']}")
    oversized = [(r["slug"], f) for r in reports for f in r["oversized_files"]]
    for slug, path in oversized:
        print(f"  WARNING {slug}/{path} exceeds 50MB; GitHub rejects files over 100MB")

    if totals["downloaded_files"] == 0:
        print("HARD FAILURE: zero files obtained", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
