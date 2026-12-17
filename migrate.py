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
import gzip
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
    "manifest", "webmanifest", "properties", "lang", "level", "map",
    "babylon",
    "gltf", "glb", "fnt", "tmx", "tsx", "csv", "ini", "ktx", "basis",
    "simple", "3ds", "obj", "sfd", "pjs", "arcd", "arci",
    "projectc", "dmanifest",
}

# Extensions whose contents are scanned for further references.
PARSE_EXTS = {
    "html", "htm", "css", "js", "mjs", "json", "txt", "xml",
    "manifest", "webmanifest", "properties", "lang", "map", "atlas",
    "level", "pjs",
}

MAX_PARSE_BYTES = 32 * 1024 * 1024     # don't regex-scan huge blobs
GITHUB_FILE_LIMIT = 100 * 1024 * 1024  # hard push limit per file
GITHUB_FILE_WARN = 50 * 1024 * 1024

USER_AGENT = "classroom-games-migrate/2.0 (+https://unblockedgamesclassroom.github.io)"

# v2 caps: referenced/high-confidence only, no guessing storms.
MAX_FILES_PER_GAME = 2000
MAX_TEMPLATE_EXPANSIONS = 350
MAX_DIR_RETRY_PROBES = 600
INDEX_ALTERNATIVES = ["index.htm", "game.html", "main.html"]  # + <slug>.html
AUDIO_SWAPS = {"wav": ["m4a", "ogg", "mp3"], "mp3": ["ogg", "m4a", "wav"],
               "ogg": ["m4a", "mp3", "wav"], "m4a": ["ogg", "mp3", "wav"]}
IMAGE_SWAPS = {"png": ["jpg", "webp"], "jpg": ["png", "webp"],
               "jpeg": ["png", "webp"], "webp": ["png", "jpg"]}

# --- reference extraction -------------------------------------------------

ATTR_RE = re.compile(
    r"""(?:src|href|data-src|data-href|data-processing-sources|poster|action|background|longdesc|cite)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'`=<>]+))""",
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
QUOTED_RE = re.compile(r"""(?:"([^"\\\n]{0,512})"|'([^'\\\n]{0,512})'|`([^`\\$]{0,512})`)""")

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


# v2: unquoted path tokens. OpenFL/Haxe (Run 3, Soccer Bros, Moto X3M,
# Basketball Stars, Stencyl) embed the asset manifest as a serialized
# unquoted blob:  ...y43:img%2Fmenu%2FAngel.pngR2i3343...  and the real
# audio file is often .m4a where code asks for .wav. Quoted-string
# extraction alone missed ~1,300 of the 1,982 missing files.
# NOTE: a regex for path tokens catastrophically backtracks on
# minified JS (division-operator chains). Linear span scan instead.
TOKEN_SPAN_RE = re.compile(r"[A-Za-z0-9_@+./%-]{4,240}")
TOKEN_DIRS = ("__ext__/", "assets/", "img/", "images/", "media/", "data/", "sounds/",
              "audio/", "fonts/", "levels/", "lang/", "graphics/",
              "music/", "sfx/", "tiles/", "maps/", "build/",
              "streamingassets/", "characters/", "ui/")
TOKEN_EXTS = sorted(KNOWN_EXTS | {"cur"}, key=len, reverse=True)


def extract_tokens(text):
    """Unquoted serialized-manifest paths (OpenFL/Haxe) + known-dir paths.

    Serialized form img%2Fmenu%2FAngel.pngR2i3343: decode %2F, then trim
    trailing serializer junk by cutting at the first known extension.
    """
    out = []
    for m in TOKEN_SPAN_RE.finditer(text):
        value = m.group(0)
        if "%2" in value:
            value = urllib.parse.unquote(value)
        elif not value.lower().startswith(TOKEN_DIRS):
            continue
        if "/" not in value or value.startswith(("node_modules/", "//")):
            continue
        # Extension-less audio paths (ImpactJS media/audio/bgm): the
        # runtime appends .mp3/.ogg per capability; probe both + m4a.
        if value.lower().startswith(TOKEN_DIRS) \
                and re.search(r"/(audio|sounds|music|sfx)/", "/" + value.lower()) \
                and "." not in value.rsplit("/", 1)[-1]:
            out += [value + ext for ext in (".mp3", ".ogg", ".m4a")]
            continue
        if value.startswith("__ext__/") and has_known_ext(value):
            out.append(value)
            continue
        parts = value.split(".")
        for i in range(1, len(parts)):
            ext = parts[i].lower()
            hit = next((k for k in TOKEN_EXTS if ext.startswith(k)), None)
            if hit:
                candidate = ".".join(parts[:i]) + "." + hit
                if ".." not in candidate and not candidate.startswith("/"):
                    out.append(candidate)
                break
    return out


# Template literals / concatenation building filenames at runtime:
#   `flags/${code}.svg`   "assets/lang/" + lang + ".json"
TEMPLATE_RE = re.compile(r"`([^`$]{0,160})\$\{[^}]+\}([^`]{0,80})`")
CONCAT_RE = re.compile(
    r"""(?:"([^"\n]{0,160})"|'([^'\n]{0,160})')\s*\+\s*(?:\([^)]{1,40}\)|[A-Za-z_$][\w$.\[\]]*)\s*\+\s*(?:"([^"\n]{0,80})"|'([^'\n]{0,80})')"""
)
VAR_ASSIGN_RE = re.compile(
    r"""(?:var|let|const)?\s*\b(buildUrl|baseUrl|basePath|assetPath|assetsPath|path|dir|root)\s*=\s*(?:"([^"]{1,120})"|'([^']{1,120})')"""
)
VAR_CONCAT_RE = re.compile(
    r"""\b(buildUrl|baseUrl|basePath|assetPath|assetsPath)\s*\+\s*(?:"(/[^"\n]{1,200})"|'(/[^'\n]{1,200})')"""
)
GODOT_EXEC_RE = re.compile(r"""executable\s*[:=]\s*(?:"([^"]{1,80})"|'([^']{1,80})')""")
UNITY_URL_KEY_RE = re.compile(
    r"""\b(\w{0,30}Url)\s*[:=]\s*(?:"([^"]*)"|'([^']*)')"""
)


def _template_candidates(text, prefix, suffix):
    """Expand `prefix${var}suffix` using short code values in same file.

    Only when suffix is a bare extension and prefix ends with '/'
    (flags/${code}.svg). Candidates are quoted short tokens; capped.
    """
    if not re.fullmatch(r"\.[a-z0-9]{2,5}", suffix or ""):
        return []
    if not prefix.endswith("/") and re.search(r"(level|stage|map)\d*$", prefix or ""):
        return [prefix + str(i) + suffix for i in range(1, 21)]
    if not prefix.endswith("/"):
        return []
    if suffix == ".svg":
        values = set(re.findall(r'"([A-Z]{2})"', text))
    else:
        values = set(re.findall(r'"([A-Za-z0-9_-]{2,16})"', text))
        # Too many generic words = not a code list; do not storm.
        if len(values) > MAX_TEMPLATE_EXPANSIONS:
            return []
    return [prefix + v + suffix for v in sorted(values)][:MAX_TEMPLATE_EXPANSIONS]


def extract_runtime_refs(text):
    """Files built at runtime from stems + suffix/dir evidence in-file.

    Returns (refs, probes): exact-pattern refs, plus lower-confidence
    stem x extension cross-products that should only be probed.
    Covers e.g. Cookie Clicker (Loader.domain="img/", base:"farm" with
    art.base+".png"/+"Background.png", pic:"milkPlain"/"bgBlue",
    choose(grandmaList)+".png", sounds:[...] with "snd/"+sounds[i]+".mp3",
    file:"FR" with "loc/"+lang+".js", "snd/pop"+Math.floor(...*3+1)+".mp3")
    and Construct 3 data.json audio (["music",[["audio/webm",".webm",N]]]
    under "media/").
    """
    refs, probes = [], []
    domain_m = re.search(r"""\.domain\s*=\s*["']([\w./-]+/)["']""", text)
    domain = domain_m.group(1) if domain_m else ""

    # "prefix" + choose([1,2]) / Math.floor(Math.random()*N+1) /
    # (cond ? "a" : "b") + ".ext"
    for m in re.finditer(
            r"""(?:"(?P<prefix_a>[^"\n]{0,160})"|'(?P<prefix_b>[^'\n]{0,160})')\s*\+\s*"""
            r"""(?:choose\(\[(?P<nums>[\d,\s]+)\]\)"""
            r"""|Math\.floor\(Math\.random\(\)\s*\*\s*(?P<count>\d+)"""
            r"""(?:\s*\+\s*(?P<lo>\d+))?\)"""
            r"""|\([^()]*\?\s*["'](?P<ta>[\w-]+)["']\s*:\s*["'](?P<tb>[\w-]+)["']\s*\))"""
            r"""\s*\+\s*["'](?P<suffix>\.[a-z0-9]{2,5})[^"'\n]{0,80}["']""", text):
        prefix = m.group("prefix_a") or m.group("prefix_b") or ""
        if "url(" in prefix:
            prefix = prefix.rsplit("url(", 1)[1]
        if not re.fullmatch(r"[\w./-]*", prefix):
            continue
        if m.group("nums"):
            values = [v.strip() for v in m.group("nums").split(",") if v.strip()]
        elif m.group("count"):
            lo = int(m.group("lo") or 0)
            if int(m.group("count")) > 20:
                continue
            values = [str(n) for n in range(lo, lo + int(m.group("count")))]
        else:
            values = [m.group("ta"), m.group("tb")]
        refs += [prefix + v + m.group("suffix") for v in values]

    # base:"farm" + art.base + ".png" / "Background.png"
    base_suffixes = sorted(set(re.findall(
        r"""\.base\s*\+\s*["']([\w.-]*\.[a-z0-9]{2,5})["']""", text)))
    if base_suffixes:
        for stem in sorted(set(re.findall(
                r"""\bbase:\s*["']([\w-]+)["']""", text)))[:200]:
            refs += [domain + stem + suffix for suffix in base_suffixes]

    # pic:"milkPlain" (pic += ".png") / pic:"bgBlue" (bg + ".jpg"):
    # stem is exact, extension pairing is not, so probe both.
    pic_suffixes = sorted(set(re.findall(
        r"""\.(?:pic|bg)\s*\+?=\s*["'](\.[a-z0-9]{2,5})["']""", text))
        | set(re.findall(
            r"""\.bg\s*\+\s*["'](\.[a-z0-9]{2,5})["']""", text)))
    if pic_suffixes:
        for stem in sorted(set(re.findall(
                r"""\bpic:\s*["']([\w-]+)["']""", text)))[:200]:
            probes += [domain + stem + suffix for suffix in pic_suffixes]

    # choose(list) + ".png" where list=[...]; list.push("stem")
    for m in re.finditer(
            r"""choose\(\s*(\w+)\s*\)\s*\+\s*["'](\.[a-z0-9]{2,5})["']""", text):
        var, suffix = m.group(1), m.group(2)
        window = text[max(0, m.start() - 4000):m.start()]
        stems = set(re.findall(
            r"""\b""" + var + r"""\.push\(\s*["']([\w-]+)["']""", window))
        init = None
        for init in re.finditer(
                r"""\b""" + var + r"""\s*=\s*\[([^\]]{0,2000})\]""", window):
            pass  # last assignment before choose() wins
        if init:
            stems |= set(re.findall(r"""["']([\w-]+)["']""", init.group(1)))
        refs += [domain + stem + suffix for stem in sorted(stems)[:200]]

    # "dir/" + expr.prop[i] + ".ext" with prop: ["stem", ...]
    for m in re.finditer(
            r"""["']([\w./-]+/)["']\s*\+\s*[\w$.]+\.(\w+)\[[^\]]+\]"""
            r"""\s*\+\s*["'](\.[a-z0-9]{2,5})["']""", text):
        directory, prop, suffix = m.groups()
        array = re.search(
            r"""\b""" + prop + r"""\s*[:=]\s*\[([^\]]{0,8000})\]""", text)
        if array:
            uncommented = re.sub(r"//[^\n]*", "", array.group(1))
            stems = re.findall(r"""["']([\w-]+)["']""", uncommented)
            refs += [directory + stem + suffix for stem in stems[:200]]

    # "loc/" + lang + ".js" with file:"FR" values
    for m in re.finditer(
            r"""["']([\w./-]+/)["']\s*\+\s*(?:lang|language|file|code)"""
            r"""\s*\+\s*["'](\.[a-z0-9]{2,5})(?:\?[^"']*)?["']""", text):
        directory, suffix = m.groups()
        stems = sorted(set(re.findall(
            r"""\bfile:\s*["']([\w-]+)["']""", text)))[:50]
        refs += [directory + stem + suffix for stem in stems]

    # GameMaker HTML5 (Retro Bowl): sound table entries
    # (_61:"snd_click") load at runtime as <html5game-dir>/<stem>.ogg
    # (or .mp3), and localisation loads as
    # "Language"+code+".txt" / "Language"+code+"_"+mode+".txt"
    # (code US/JP, mode FR/CO/QB) built by concatenation, so no quoted
    # filename exists to crawl. Missing LanguageUS.txt shipped raw
    # @UI_* keys on GitHub Pages; missing snd_*.ogg shipped silent.
    if "GameMaker" in text or "html5game" in text:
        gm_dir = "html5game/"
        m = re.search(r'_Vl:\s*"([\w./-]+)"', text)
        if m:
            gm_dir = m.group(1).strip("/") + "/"
        stems = sorted(set(re.findall(r'_61:\s*"([\w-]+)"', text)))
        refs += [gm_dir + s + ".ogg" for s in stems]
        probes += [gm_dir + s + ".mp3" for s in stems]
        if '"Language"' in text:
            for code in ("US", "JP"):
                # LanguageJP.txt is absent on the R2 source itself;
                # only the default US file is a hard reference.
                (refs if code == "US" else probes).append(
                    gm_dir + "Language" + code + ".txt")
                for mode in ("FR", "CO", "QB"):
                    probes.append(
                        gm_dir + "Language" + code + "_" + mode + ".txt")

    # Fireboy & Watergirl (Phaser/Azerion): temple atlas loads as
    # "assets/atlasses/Temples/"+templeId+"/TempleAssets.png|json"
    # (id from game.json, e.g. "crystal") and sounds as
    # "assets/audio/"+Capitalised(name)+".mp3" from name arrays.
    if "atlasses/Temples/" in text:
        for tid in ("crystal", "forest", "ice", "light", "water", "fire"):
            probes += [f"assets/atlasses/Temples/{tid}/TempleAssets.png",
                       f"assets/atlasses/Temples/{tid}/TempleAssets.json"]
        for arr in re.findall(r'\[((?:"[A-Za-z]+",?){3,})\]', text):
            for n in re.findall(r'"([A-Za-z]+)"', arr):
                probes.append("assets/audio/" + n[0].upper() + n[1:] + ".mp3")
        for n in ("Death", "Diamond", "Door", "Freeze", "Melt", "Lever",
                  "Pusher", "Platform", "Wind", "Clock", "Slider",
                  "LightPusher", "MenuMusic"):
            probes.append("assets/audio/" + n + ".mp3")

    # Construct 3 data.json: ["music",[["audio/webm; codecs=opus",
    # ".webm",243390]],false] under the "media/" project string.
    if '"project"' in text and '"media/"' in text:
        for m in re.finditer(r"""\["([\w-]+)",\[\["audio/""", text):
            window = text[m.start():m.start() + 300]
            for ext in sorted(set(re.findall(
                    r"""","(\.(?:webm|ogg|m4a|mp3|wav))",\d+""", window))):
                refs.append("media/" + m.group(1) + ext)

    # Phaser list classes (Basketball Stars / MadPuffers): asset keys
    # live in minified classes
    #   t.Interface="interface",...,t.preloadList=[t.Preloader],
    #   t.list=[t.Interface,t.Gameplay,t.Achiev,t.Preloader]
    # and the loader builds paths per class, e.g.
    #   Atlases.list.forEach(function(t){load.atlas(t,
    #     "assets/atlases/"+i+t+".png","assets/atlases/"+i+t+".json")})
    #   Sounds.list.forEach(...["assets/sound/"+t+".ogg",...".mp3"])
    # with i="x"+GAME_SCALE+"/" (GAME_SCALE=1).  Which stem set belongs
    # to which loader template is not recoverable from the minified
    # module graph, so cross stem sets x templates as bounded probes:
    # real files download, wrong pairings 404 as probes, never as
    # missing references.
    if "preloadList" in text:
        stem_sets = []
        for m in re.finditer(
                r"""\.preloadList=\[([^\]]{0,500})\],(\w)\.list=\[([^\]]{0,1000})\]""",
                text):
            var = m.group(2)
            window = text[max(0, m.start() - 3000):m.start()]
            # Assignments for this class follow its constructor's
            # "return"; earlier text is the previous module.
            window = window.rsplit("return ", 1)[-1]
            assigns = dict(re.findall(
                r"\b" + var + r"""\.([\w$]+)=["']([\w./-]{1,80})["']""",
                window))
            # Inline assignment inside the list itself, e.g. Moto X3M 3
            # preloadList=[n.Objects="objects"]: the stem exists only
            # there, not in the constructor window above.
            assigns.update(re.findall(
                r"\b" + var + r"""\.([\w$]+)=["']([\w./-]{1,80})["']""",
                m.group(1) + " " + m.group(3)))
            props = re.findall(
                r"\b" + var + r"\.([\w$]+)", m.group(1) + " " + m.group(3))
            stems = [assigns[p] for p in props if p in assigns]
            if stems and stems not in stem_sets:
                stem_sets.append(stems)
        if stem_sets:
            scale_m = re.search(r"GAME_SCALE\s*=\s*(\d+(?:\.\d+)?)", text)
            scale = "x" + (scale_m.group(1) if scale_m else "1") + "/"
            templates = set()
            for m in re.finditer(
                    r"""["']([\w./-]+/)["']\s*\+\s*[\w$.]+\s*\+"""
                    r"""\s*(?:[\w$.]+\s*\+\s*)?["'](\.[a-z0-9]{2,5})["']""",
                    text):
                directory, suffix = m.groups()
                if not directory.lower().startswith(TOKEN_DIRS):
                    continue
                # "assets/atlases/"+i+t+".png": two vars between dir
                # and suffix means the first is the scale segment.
                two_vars = bool(re.search(
                    r"""["']""" + re.escape(directory) +
                    r"""["']\s*\+\s*[\w$.]+\s*\+\s*[\w$.]+\s*\+""",
                    text[m.start():m.end()]))
                templates.add((directory + (scale if two_vars else ""),
                               suffix))
            all_stems = sorted({s for stems in stem_sets for s in stems
                                if "/" not in s})[:200]
            # Round-robin across templates before capping: sequential
            # truncation starved the alphabetically-last templates
            # (assets/sound/, assets/sounds/) whenever stems x
            # templates exceeded the cap, losing every sound file.
            phaser_probes = []
            for stem in all_stems:
                for directory, suffix in sorted(templates)[:20]:
                    phaser_probes.append(directory + stem + suffix)
            probes += phaser_probes[:800]

    # Unity buildUrl sibling (Slope 2): buildUrl="Build" is declared
    # but loaderUrl/dataUrl/frameworkUrl/codeUrl are bare filenames
    # ("WebGL2Players v1.1.data.unityweb"). The browser resolves them
    # against the page, so the bare ref is the hard reference; the
    # Build/ sibling is only a probe for exports that keep the
    # payloads in the build directory despite the bare config.
    if "buildUrl" in text:
        build_m = re.search(
            r"""\bbuildUrl\s*=\s*(?:"([^"]{1,120})"|'([^']{1,120})')""",
            text)
        build_dir = ""
        if build_m:
            build_dir = next(g for g in build_m.groups() if g is not None)
        if build_dir and "://" not in build_dir:
            for m in UNITY_KEY_RE.finditer(text):
                value = next(g for g in m.groups()[1:] if g is not None)
                if "/" not in value and has_known_ext(value):
                    probes.append(build_dir.rstrip("/") + "/" + value)

    # Webpack chunk / wasm hash maps (Sandspiel, Rust wasm-bindgen):
    #   ""+({}[e]||e)+"."+{1:"179d268c...",2:"a41e16eb..."}[e]+".js"
    #   fetch(""+{22:"d6bb8247..."}[e]+".module.wasm")
    # No quoted filename exists; the id->hash map is the only
    # evidence. Chunk files are <id-or-name>.<hash>.js, wasm files
    # are <hash>.module.wasm (no id prefix).
    for m in re.finditer(
            r"""\+\s*["']\.["']\s*\+\s*\{([\d\s:,"'a-f]+)\}\s*"""
            r"""\[[^\]]+\]\s*\+\s*["'](\.[a-z0-9.]{2,12})["']""", text):
        entries = re.findall(r"""(\d+)\s*:\s*["']([0-9a-f]{8,})["']""",
                             m.group(1))
        # Optional name map immediately before: ({1:"foo"}[e]||e)
        window = text[max(0, m.start() - 160):m.start()]
        name_map = {}
        name_m = re.search(r"\{([\d\s:,\"'\w-]+)\}\s*\[[^\]]+\]\s*\|\|",
                           window)
        if name_m:
            name_map = dict(re.findall(
                r"""(\d+)\s*:\s*["']([\w-]+)["']""", name_m.group(1)))
        refs += [f"{name_map.get(i, i)}.{h}{m.group(2)}"
                 for i, h in entries]
    for m in re.finditer(
            r"""\{([\d\s:,"'a-f]+)\}\s*\[[^\]]+\]\s*\+\s*"""
            r"""["'](\.(?:module\.)?wasm)["']""", text):
        entries = re.findall(r"""(\d+)\s*:\s*["']([0-9a-f]{8,})["']""",
                             m.group(1))
        refs += [h + m.group(2) for _, h in entries]

    # Defold HTML5 (Hill Climb Racing Lite): dmloader loads
    # archive/archive_files.json (archive_location_filter prefixes
    # "archive"), whose content[].pieces[].name are the real archive
    # shards (game0.arcd...), plus <exe>_wasm.js built from
    # data-exe-name. None are quoted filenames, so a plain crawl
    # shipped only index+wasm = black screen after load.
    if "dmloader" in text or "data-exe-name" in text:
        refs.append("archive/archive_files.json")
        for exe in sorted(set(re.findall(
                r'data-exe-name\s*=\s*["\']([\w-]+)["\']', text))):
            refs += [exe + ".wasm", exe + "_wasm.js"]
            probes.append(exe + "_asmjs.js")
    if '"pieces"' in text and '"content"' in text:
        try:
            desc = json.loads(text)
            for entry in desc.get("content", []):
                for piece in entry.get("pieces", []):
                    if piece.get("name"):
                        refs.append("archive/" + piece["name"])
        except (ValueError, AttributeError):
            pass

    # Nut Simulator: "images/nuts/"+bgNum+".jpg" numbered concat.
    # Probes, not hard refs: only 1-22 exist on R2 (23-30 404), and
    # hard refs made a complete 41/41 game look gapped.
    for m in re.finditer(r'["\']([\w./-]+/)["\']\s*\+\s*\w+\s*\+\s*["\'](\.[a-z0-9]{2,5})["\']', text):
        if "nuts" in m.group(1):
            probes += [m.group(1) + str(n) + m.group(2) for n in range(1, 31)]
    # Recoil/Fancade Poki: patch/poki-sdk.js dynamically loads
    # "patch/poki-sdk-"+(kids?"kids":"core")+"-"+version+".js" with
    # version defaulting to a "vX.Y.Z" literal in the same file; the
    # full core filename is never quoted, so a literal regex missed
    # it and PokiSDK.init() queued forever (Subway pattern).
    for core in sorted(set(re.findall(r'poki-sdk-core-v[\d.]+\.js', text))):
        refs.append("patch/" + core)
    if "poki-sdk-" in text:
        for ver in sorted(set(re.findall(r'["\'](v\d+\.\d+\.\d+)["\']', text))):
            refs.append("patch/poki-sdk-core-" + ver + ".js")
            probes.append("patch/poki-sdk-kids-" + ver + ".js")
    # Uno sprites/sounds: "./sprites/*.png|jpg" and
    # {path:"./sounds/",filename:"click"} (+".mp3" in the loader)
    # in js/main.js resolve against the page root, not js/.
    if "sprites/" in text:
        for stem, ext in sorted(set(re.findall(
                r'["\'](?:\./)?sprites/([\w-]+)\.(png|jpg)["\']', text))):
            refs.append("sprites/" + stem + "." + ext)
    for directory, stem in sorted(set(re.findall(
            r'path:\s*["\']\./([\w./-]+/)["\']\s*,\s*filename:\s*["\']([\w-]+)["\']',
            text))):
        refs.append(directory + stem + ".mp3")
    # Drag Racing Club (Phaser/Inlogic): "assets/imgs/"+Z+"/pak_game.png"
    # with Z="hd" assigned in-file, plus car atlases
    # "assets/imgs/"+Z+"/cars/"+carTypes[e]+".png|.json" where
    # carTypes="car20 car27 ...".split(" "). The "/pak_game.png"
    # suffix is not a bare extension, so template expansion dropped
    # all 60 hd/car files (30/90 crawled).
    for m in re.finditer(
            r'["\']([\w./-]+/)["\']\s*\+\s*(\w+)\s*\+\s*["\'](/[\w./-]+\.[a-z0-9]{2,5})["\']',
            text):
        prefix, var, suffix = m.groups()
        values = sorted(set(re.findall(
            r'\b' + var + r'\s*=\s*["\']([\w-]+)["\']', text)))
        for value in values[:4]:
            refs.append(prefix + value + suffix)
    car_m = re.search(r'carTypes\s*=\s*["\']([\w ]+)["\']\.split', text)
    if car_m and "/cars/" in text:
        dirs = sorted(set(re.findall(r'\bZ\s*=\s*["\']([\w-]+)["\']', text))) or ["hd"]
        for directory in dirs[:2]:
            for stem in car_m.group(1).split():
                refs += ["assets/imgs/" + directory + "/cars/" + stem + ".png",
                         "assets/imgs/" + directory + "/cars/" + stem + ".json"]

    # Source maps are named only in a trailing comment, never quoted.
    # Probe (not hard ref): many exports ship without maps.
    for m in re.finditer(r"sourceMappingURL=([\w./-]+\.map)\b", text):
        probes.append(m.group(1))

    # NOT discovered, deliberately: combineParts() shard loaders
    # (Among Us index.html). It builds Build/AmongUsWeb.data.part1-6,
    # .wasm.part1-9, loader/framework, StreamingAssets/aa/... and a
    # 589,939,296-byte bundle in .part01-34 from
    # JSDELIVR=new URL("./",document.baseURI) -- ~864 MB total,
    # although the manifest claims 2 files / 27,528 bytes, which is
    # exactly index.html + catalog-cover.webp. HEAD checks
    # 2026-12-17: Build/ and StreamingAssets/ 404 on the R2 prefix,
    # so the parts are NOT there to migrate; the index only works
    # inside a play shell that points baseURI at the external shard
    # folder (its own comment says so). Copying it to Pages without
    # that base ships a loader that 404s every part, and even with
    # the parts, ~864 MB breaks the 800 MB repo target and ~115
    # plays would eat the Pages monthly bandwidth soft cap. Do not
    # swap Among Us, and do not "fix" this by adding combineParts
    # expansion here without locating the shard source plus a
    # dedicated-repo + bandwidth decision first. The same
    # caution applies to external-CDN wrappers (Supercar Battle loads
    # Build/* from cdn.jsdelivr.net/gh/unbilgicox/docsgogl@main):
    # copying only index.html preserves that dependency exactly, and
    # resolve() already drops the cross-host /Build.* references.

    return refs, probes


def extract_refs(text, ext):
    """Return raw reference strings found in a text file."""
    refs = []
    text = text.replace("\\/", "/")  # JSON-escaped slashes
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
    # UnityLoader.instantiate("container", "get.json", {...}) — the
    # config JSON is a positional arg, not a *Url key (1v1.LOL).
    for m in re.finditer(
            r"""UnityLoader\.instantiate\s*\(\s*(?:"[^"]*"|'[^']*')\s*,\s*(?:"([^"]*)"|'([^']*)')""",
            text):
        refs.append(next(g for g in m.groups() if g is not None))
    # Unity 2019 Build/<name>.json: wasmCodeUrl/asmCodeUrl/etc. (v1 only
    # matched dataUrl/frameworkUrl/codeUrl and missed siblings when the
    # quoted pass resolved them against the wrong directory).
    for m in UNITY_URL_KEY_RE.finditer(text):
        value = next(g for g in m.groups()[1:] if g is not None)
        if has_known_ext(value.split("?")[0]):
            refs.append(value)
    # Godot: executable name -> sibling export files.
    for m in GODOT_EXEC_RE.finditer(text):
        name = next(g for g in m.groups() if g is not None)
        if "/" not in name and "." not in name:
            refs += [name + suffix for suffix in
                     (".pck", ".wasm", ".js", ".audio.worklet.js", ".side.wasm")]
    # var buildUrl = "Build";  dataUrl: buildUrl + "/x.data.unityweb"
    varmap = {}
    for m in VAR_ASSIGN_RE.finditer(text):
        varmap[m.group(1)] = next(g for g in m.groups()[1:] if g is not None)
    for m in VAR_CONCAT_RE.finditer(text):
        suffix = next(g for g in m.groups()[1:] if g is not None)
        if m.group(1) in varmap:
            refs.append(varmap[m.group(1)].rstrip("/") + suffix)
    # Runtime-built filenames: templates and concatenation.
    for m in TEMPLATE_RE.finditer(text):
        refs += _template_candidates(text, m.group(1), m.group(2))
    for m in CONCAT_RE.finditer(text):
        prefix = m.group(1) if m.group(1) is not None else m.group(2)
        suffix = m.group(3) if m.group(3) is not None else m.group(4)
        refs += _template_candidates(text, prefix, suffix)
    # Unquoted serialized-manifest path tokens (OpenFL/Haxe/Stencyl).
    refs += extract_tokens(text)
    # Dir-prefix x bare-filename: 'root':'media/scenes/' + level file
    # 'game-scene.babylon' quoted separately. Capped cross product.
    quoted = [next(g for g in m.groups() if g is not None)
              for m in QUOTED_RE.finditer(text)]
    dir_prefixes = {q for q in quoted
                    if q.endswith("/") and q.lower().startswith(TOKEN_DIRS)
                    and len(q) < 80}
    bare_files = {q for q in quoted
                  if "/" not in q and not q.startswith(".") and has_known_ext(q)
                  and re.fullmatch(r"[A-Za-z0-9_@+.-]+", q)}
    # Quoted-string regex can be swallowed by stray quotes in minified
    # code; span scan recovers dir prefixes + rare-ext bare filenames
    # (media/scenes/ + game-scene.babylon).
    rare_exts = {"babylon", "gltf", "glb", "pck", "wasm", "unityweb",
                 "swf", "atlas", "skel", "fnt", "tmx", "bundle"}
    for m in TOKEN_SPAN_RE.finditer(text):
        value = m.group(0)
        if value.endswith("/") and value.lower().startswith(TOKEN_DIRS) \
                and len(value) < 80:
            dir_prefixes.add(value)
        elif "/" not in value and not value.startswith(".") \
                and ext_of(value) in rare_exts:
            bare_files.add(value)
    dir_prefixes = sorted(dir_prefixes)[:10]
    bare_files = sorted(bare_files)[:60]
    for prefix in dir_prefixes:
        for name in bare_files:
            refs.append(prefix + name)
    # Split-file mergers: fileMergerConfig {name, parts:N} + basePath,
    # parts are 1-indexed (Geometry Dash Lite); DATA_FILE/DATA_PARTS
    # style vars are 0-indexed under buildUrl (Superbike).
    fm = re.search(r"fileMergerConfig\s*=\s*\{(.*?)\}\s*;", text, re.S)
    if fm:
        bp = re.search(r"basePath\s*:\s*['\"]([^'\"]*)['\"]", fm.group(1))
        base = bp.group(1) if bp else ""
        for name, parts in re.findall(
                r"name\s*:\s*['\"]([^'\"]+)['\"]\s*,\s*parts\s*:\s*(\d+)",
                fm.group(1)):
            refs += [base + name + ".part%d" % i
                     for i in range(1, int(parts) + 1)]
    file_vars = dict(re.findall(
        r"\b(\w+)_FILE\s*=\s*['\"]([^'\"]+)['\"]", text))
    part_vars = dict(re.findall(r"\b(\w+)_PARTS\s*=\s*(\d+)", text))
    build_m = re.search(r"\bbuildUrl\s*=\s*['\"]([^'\"]+)['\"]", text)
    build_dir = (build_m.group(1).rstrip("/") + "/") if build_m else ""
    for key, fname in file_vars.items():
        if key in part_vars:
            refs += [build_dir + fname + ".part%d" % i
                     for i in range(int(part_vars[key]))]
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
    # Query/fragment are cache-busters (./Aground.js?version=2.0.7);
    # strip before the garbage filter, which rejects '=' etc.
    if "://" not in ref:
        ref = ref.split("?")[0].split("#")[0]
    if not ref or ref.lower().startswith(SKIP_SCHEMES):
        return None
    if "${" in ref or "{{" in ref or "%s" in ref:  # runtime template
        return None
    # v2 garbage filter: minified-code fragments v1 fetched as files
    # (")!=_0x...", "Promise.map", ".png", 300-char locale( strings).
    if len(ref) > 240 or any(c in ref for c in "(){};=<>'\""):
        return None
    basename = ref.split("?")[0].rstrip("/").rsplit("/", 1)[-1]
    if basename.startswith(".") or not re.fullmatch(
            r"[A-Za-z0-9_@%+. -]+", basename):
        return None
    if " " in ref and "://" not in ref:
        # Spaces are real in some Unity exports (Slope 2:
        # "WebGL2Players v1.1.data.unityweb", bare, no slash) and
        # were silently dropped here, so the whole Unity payload
        # never crawled. Allow them only when the name ends in a
        # known extension; quoted prose ("Loading game files...")
        # has no such ending and is still rejected.
        if not has_known_ext(ref.rstrip("/")):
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
        # "./" included: strings in js/main.js ("./sprites/cards.png",
        # Uno) resolve in the browser against the page, not the
        # script, and excluding "./" lost the fallback to the earlier
        # js/sprites/... 404 (seen-set dedupe kept the no-fallback copy).
        if not ref.startswith(("/", "http://", "https://", "../")):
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
    # Root-relative export paths (Sandspiel site.webmanifest icon
    # "/assets/android-chrome-192x192.png"): the export was built
    # for a domain root and mirrored under the prefix with the same
    # structure, so /assets/... means <prefix>assets/... . Only
    # known game-asset directories remap; site-root scripts such as
    # Slope 2's /js/all.js and /favicon.ico stay dropped.
    first = path.lstrip("/").split("/", 1)[0].lower() + "/"
    if first in TOKEN_DIRS:
        return prefix_url + path.lstrip("/"), None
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


def probe_candidates(relpaths, slug=""):
    """Extra files to try, only where referenced patterns suggest them.

    No brute forcing: each probe is a sibling implied by a file that was
    actually referenced.
    """
    probes = {"catalog-cover.webp", "catalog-cover.png", "favicon.ico",
              "favicon.png"}
    if slug:
        # Unreferenced package cover named after the game
        # (Basketball Stars: assets/images/basketball-stars.png).
        probes |= {slug + ".png", "assets/images/" + slug + ".png",
                   "assets/images/" + slug + ".webp",
                   "assets/images/" + slug + ".jpg"}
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
    # Engine seeds: files the runtime loads by fixed name, never quoted
    # in the page. Construct 2 c2runtime.js fetches data.js (which then
    # lists every images/* file); Construct 3 uses data.json.
    for rel in relpaths:
        directory, _, name = rel.rpartition("/")
        prefix = (directory + "/") if directory else ""
        seeds = []
        if name == "c2runtime.js":
            seeds = ["data.js", "offline.js", "appmanifest.json",
                     "../data.js", "../offline.js"]
        elif name in ("c3runtime.js", "main.js", "scripts.js"):
            seeds = ["data.json", "offline.json", "appmanifest.json",
                     "../data.json", "../offline.json", "../appmanifest.json"]
        elif name.endswith(".loader.js"):
            stem = name[: -len(".loader.js")]
            seeds = [stem + ".data", stem + ".framework.js", stem + ".wasm",
                     stem + ".data.br", stem + ".framework.js.br",
                     stem + ".wasm.br", stem + ".data.gz",
                     stem + ".framework.js.gz", stem + ".wasm.gz",
                     # UnityWeb (gzip) payload naming, e.g. Slope 2
                     # "WebGL2Players v1.1.data.unityweb".
                     stem + ".data.unityweb",
                     stem + ".framework.js.unityweb",
                     stem + ".wasm.unityweb"]
        for seed in seeds:
            if prefix + seed not in have:
                probes.add(prefix + seed)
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
        for n in list(range(lo, hi + 1)) + list(range(hi + 1, hi + 11)):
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
        self.skipped_game = False
        self.capped = 0
        self.swap_probes = 0
        self.dir_retry_probes = 0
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


def gzip_unityweb(dest):
    """R2/Cloudflare serves .unityweb decompressed to the crawler, but
    UnityLoader expects gzip-marked unityweb and GitHub Pages sends no
    Content-Encoding, so raw files are 3x larger and stall on slow
    networks. Re-gzip raw .unityweb in place; return new size or None."""
    if not dest.name.endswith(".unityweb") or not dest.is_file():
        return None
    with open(dest, "rb") as fh:
        magic = fh.read(2)
    if magic == b"\x1f\x8b":
        return None
    part = dest.with_name(dest.name + ".gzpart")
    # Compress, then splice in Unity marker header comment.
    tmp = dest.with_name(dest.name + ".gztmp")
    with open(dest, "rb") as src, open(tmp, "wb") as raw, gzip.GzipFile(
            filename="", mode="wb", compresslevel=9, fileobj=raw) as dst:
        while True:
            chunk = src.read(1024 * 1024)
            if not chunk:
                break
            dst.write(chunk)
    data = tmp.read_bytes()
    tmp.unlink()
    header = (b"\x1f\x8b\x08\x10\x00\x00\x00\x00\x00\x03"
              b"UnityWeb Compressed Content (gzip)\x00")
    part.write_bytes(header + data[10:])
    part.replace(dest)
    return dest.stat().st_size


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
    # Locally patched files must survive even --force runs;
    # re-downloading the R2 originals silently re-breaks these games.
    # Subway Surfers (2026-12-15): R2 poki-sdk.js queues init() on a
    # missing poki-sdk-core file, so the game stalls on the logo;
    # the repo copy is a resolving stub, master-loader loads it, and
    # index loads master-loader same-origin. Retro Bowl index carries
    # a PokiSDK stub (bare reference = ReferenceError on ad breaks).
    patched_files = {
        ("subway-surfers", "index.html"),
        ("subway-surfers", "master-loader.js"),
        ("subway-surfers", "poki-sdk.js"),
        ("retro-bowl", "index.html"),
    }
    keep_patched = (game.slug, rel) in patched_files or (
        rel == "index.html" and dest.is_file()
        and b"cdn.jsdelivr.net" in dest.read_bytes()[:65536])
    if dest.is_file() and dest.stat().st_size > 0 and (
            not args.force or keep_patched):
        gzip_unityweb(dest)
        size = dest.stat().st_size
        with game.lock:
            game.present[rel] = size
            game.skipped_existing += 1
            if rel == "index.html" or rel in INDEX_ALTERNATIVES + [game.slug + ".html"]:
                game.index_ok = True
        text = read_existing_text(dest)
    else:
        status, size, text = fetch(url, dest, args.timeout, args.retries)
        if status == "not_found":
            if fallback_rel:
                return [(fallback_rel, None, is_probe)]
            if rel == "index.html":
                # Entry-point alternatives; post-step copies winner to
                # index.html so Pages directory index works.
                return [(alt, None, True)
                        for alt in INDEX_ALTERNATIVES + [game.slug + ".html"]]
            with game.lock:
                if is_probe:
                    game.probe_not_found += 1
                else:
                    game.not_found.append(rel)
            # Extension swaps: code asks .wav, export ships .m4a/.ogg
            # (OpenFL/Phaser capability pick); .png vs .jpg/.webp.
            ext = ext_of(rel)
            swaps = AUDIO_SWAPS.get(ext) or IMAGE_SWAPS.get(ext) or []
            if swaps and not is_probe:
                with game.lock:
                    game.swap_probes += len(swaps)
                return [(rel[: -len(ext)] + alt, None, True) for alt in swaps]
            return []
        if status != "ok":
            with game.lock:
                game.errors.append({"path": rel, "error": status})
            return []
        new_size = gzip_unityweb(dest)
        if new_size:
            size = new_size
        with game.lock:
            game.present[rel] = size
            game.fetched += 1
            if rel == "index.html" or rel in INDEX_ALTERNATIVES + [game.slug + ".html"]:
                game.index_ok = True

    if text is None:
        return []
    discovered = []
    base_url = url
    runtime_refs, runtime_probes = extract_runtime_refs(text)
    tagged = [(raw, False) for raw in extract_refs(text, ext_of(rel))]
    tagged += [(raw, False) for raw in runtime_refs]
    tagged += [(raw, True) for raw in runtime_probes]
    for raw, is_runtime_probe in tagged:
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
        discovered.append((target_rel, fallback_rel2, is_runtime_probe))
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
                if len(game.seen) >= MAX_FILES_PER_GAME:
                    game.capped += 1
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

        # Pre-scan: merge with files already in the repo (never delete);
        # existing text files are parsed so their refs are followed.
        for game in games:
            if game.out_dir.is_dir():
                for path in sorted(game.out_dir.rglob("*")):
                    if path.is_file() and not path.name.endswith(".part"):
                        rel = path.relative_to(game.out_dir).as_posix()
                        with game.lock:
                            game.present[rel] = path.stat().st_size
                        if rel == "index.html":
                            game.index_ok = True
            if game.skipped_game:
                continue
            submit(game, "index.html", None, False)
            for rel in sorted(game.present):
                if ext_of(rel) in PARSE_EXTS:
                    submit(game, rel, None, True)
        drain()

        # Second pass: pattern-based probes (Godot siblings, numbered
        # sequences, uncompressed variants).  Probe files are parsed too,
        # and anything they reference is crawled normally.
        for game in games:
            if not game.index_ok or game.skipped_game:
                continue
            for rel in probe_candidates(sorted(game.present), game.slug):
                submit(game, rel, None, True)
        drain()

        # Observed-directory retry: bare/relative refs that 404'd may
        # live under a directory the game actually uses (assets/,
        # __ext__/.../assets/, images/, media/). Bounded probes only.
        for game in games:
            if not game.index_ok or game.skipped_game:
                continue
            dir_counts = {}
            for rel in game.present:
                directory = rel.rpartition("/")[0]
                if directory:
                    dir_counts[directory] = dir_counts.get(directory, 0) + 1
            top_dirs = [d for d, _ in sorted(
                dir_counts.items(), key=lambda kv: -kv[1])[:15]]
            probes = []
            for ref in sorted(set(game.not_found))[:200]:
                basename = ref.rsplit("/", 1)[-1]
                for directory in top_dirs:
                    candidate = directory + "/" + basename
                    if candidate not in game.present and candidate != ref:
                        probes.append(candidate)
            for rel in probes[:MAX_DIR_RETRY_PROBES]:
                game.dir_retry_probes += 1
                submit(game, rel, None, True)
        drain()

        # Entry-point copy: alt index -> index.html for Pages.
        for game in games:
            index = game.out_dir / "index.html"
            if not index.is_file():
                for alt in INDEX_ALTERNATIVES + [game.slug + ".html"]:
                    alt_path = game.out_dir / alt
                    if alt_path.is_file() and alt_path.stat().st_size > 0:
                        index.write_bytes(alt_path.read_bytes())
                        game.present["index.html"] = index.stat().st_size
                        game.index_ok = True
                        break


def guess_engine(present):
    names = list(present)
    joined = "\n".join(names)
    if any(n.endswith("c2runtime.js") for n in names):
        return "construct2"
    if any(n.endswith("c3runtime.js") for n in names):
        return "construct3"
    if ".unityweb" in joined or any(n.endswith(".loader.js") for n in names):
        return "unity"
    if any(n.endswith(".pck") for n in names):
        return "godot"
    if any(n.endswith(".swf") for n in names):
        return "flash/ruffle"
    if "nape" in joined or "box2dweb" in joined:
        return "openfl/haxe"
    return "html5/other"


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
        "engine_guess": guess_engine(game.present),
        "complete_by_count": bool(
            game.index_ok and expected_files is not None
            and downloaded_files >= expected_files),
        "source_missing": not game.index_ok,
        "skipped_game": game.skipped_game,
        "capped_refs": game.capped,
        "swap_probes": game.swap_probes,
        "dir_retry_probes": game.dir_retry_probes,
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
    parser.add_argument("--skip", default="chrome-dino,tunnel-rush",
                        help="comma-separated slugs already complete; "
                             "disk-scanned for the report, not fetched")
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
    skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    for game in games:
        game.skipped_game = game.slug in skip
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
        "games_complete_by_count": sum(
            1 for r in reports if r["complete_by_count"]),
        "source_missing": [r["slug"] for r in reports if r["source_missing"]],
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
