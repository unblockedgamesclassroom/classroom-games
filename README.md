# classroom-games

Game files for [unblockedgamesclassroom.github.io](https://unblockedgamesclassroom.github.io),
migrated from Cloudflare R2 (`assets.unblockedgamesclassroom.com`) so the
site's iframes can point at GitHub Pages instead:

```
https://unblockedgamesclassroom.github.io/classroom-games/<slug>/
```

Each game lives in a top-level directory named by its slug, with
`index.html` at `/<slug>/index.html` and all of its assets at the same
relative paths they had on R2.

## Multi-repo design

One repo cannot hold every game forever, so games are split across a
family of numbered project repos:

| Repo | Serves at | Contents |
|---|---|---|
| `classroom-games` | `unblockedgamesclassroom.github.io/classroom-games/` | first 100 games, ~561 MB |
| `classroom-games-2` | `unblockedgamesclassroom.github.io/classroom-games-2/` | next batch |
| `classroom-games-3`, … | … | … |

Rules:

- **Target ≤ 800 MB per repo.** GitHub recommends repos stay under
  ~1 GB, GitHub Pages sites are limited to 1 GB, and Pages bandwidth is
  soft-capped (~100 GB/month per site). 800 MB leaves headroom for
  updates. No single file may exceed 100 MB (hard GitHub push limit;
  the migration report flags anything over 50 MB).
- **Never name a repo after a site path** (e.g. don't call it `games`
  just because the site has `/games/<slug>/` pages). The repo name
  becomes a URL path segment on Pages; a generic numbered name lets
  games be rebalanced across repos without colliding with, or being
  confused for, the site's own page structure, and renaming a repo
  later would break every iframe pointing at it.
- The site repo (`unblockedgamesclassroom.github.io`) stays separate
  and small: it holds pages, thumbnails and `games.json`, and each
  game's `iframe_src` records which games repo (or R2, until migrated)
  serves it.
- Every games repo carries the same tooling (`migrate.py`,
  `games-manifest.json`, `.github/workflows/migrate.yml`, `.nojekyll`)
  and has GitHub Pages enabled (Settings → Pages → deploy from `main`,
  root). `.nojekyll` is required so Pages serves game files verbatim,
  including paths starting with `_`.

## How migration works

`games-manifest.json` lists each game in this repo:

```json
{"slug": "run-3",
 "prefix_url": "https://assets.unblockedgamesclassroom.com/games/mirror/run-3/",
 "expected_files": 344, "expected_bytes": 18765777}
```

`expected_files` / `expected_bytes` come from the R2 inventory and are
the ground truth the crawl is checked against.

The **Migrate games from R2** workflow (`.github/workflows/migrate.yml`)
runs on manual dispatch, or automatically when `migrate.py`,
`games-manifest.json`, or the workflow itself changes. It:

1. Runs `migrate.py` (Python stdlib only, 16 concurrent downloads).
   Starting from `<prefix_url>index.html`, the crawler recursively
   discovers same-prefix files by parsing HTML `src`/`href`/`srcset`,
   CSS `url()`/`@import`, Unity loader config values (`dataUrl`,
   `frameworkUrl`, `codeUrl`, `loaderUrl`, `streamingAssetsUrl`), and
   quoted strings in JS/JSON/text ending in a known game-file
   extension (wasm, data, unityweb, pck, atlas, audio, images, fonts,
   …). Relative, absolute and root-relative references that resolve
   inside the game prefix are followed; query strings are stripped,
   paths are URL-decoded, and anything that would escape the game
   directory is rejected. A small set of pattern-based probes runs
   afterwards (Godot `.pck`/`.wasm`/`.js` siblings, uncompressed
   variants of `.br`/`.gz` payloads, gaps/extensions of numbered file
   sequences) — no brute forcing.
2. Commits the downloaded games **in batches of 10 games, each batch
   pushed separately**, skipping batches with no changes, so no single
   push is huge and a failure mid-run still keeps earlier batches.
3. Uploads `report.json` as a workflow artifact and prints a summary:
   per game, downloaded vs expected files/bytes, missing count,
   largest file, and every referenced URL that returned 404.

Re-runs are incremental: files already in the repo are kept (but still
parsed for references) unless the workflow is dispatched with
`force: true`. 404 references and count gaps are reported, not fatal;
the workflow only fails on hard errors (bad manifest, nothing
downloaded at all).

### Known crawler limitations

A static crawler cannot see filenames a game **constructs at runtime**
(string concatenation, level packs loaded from a manifest fetched
later, `StreamingAssets` contents only named inside the Unity data
file, etc.). That is exactly what the expected-count comparison is
for: if `report.json` shows `missing_count > 0` for a game, some of
its files were not discovered. **Keep that game's iframe on R2** until
the gap is closed (add the missing files manually, or extend the
crawler), and play-test every game after switching its iframe even
when counts match — matching counts prove completeness, not that the
game boots.

## Adding future games

1. Upload the game to R2 as today and note its prefix URL, file count
   and total bytes from the R2 inventory.
2. Check this repo's current size (`report.json` totals, or the repo
   size on GitHub). If adding the game would push it past ~800 MB,
   start the next repo instead (below).
3. Append `{slug, prefix_url, expected_files, expected_bytes}` to
   `games-manifest.json` and push. The workflow runs automatically,
   downloads the game, and commits it under `/<slug>/`.
   (Or dispatch the workflow manually with `only: <slug>`.)
4. Check the run summary / `report.json` artifact: `missing_count`
   must be 0 and `index_ok` true. Play-test
   `https://unblockedgamesclassroom.github.io/classroom-games/<slug>/`.
5. Only then switch the game's `iframe_src` in the site repo to
   `/classroom-games/<slug>/`. Keep the R2 copy as fallback until the
   Pages copy is verified in production.

## Starting a new repo (`classroom-games-2`, …)

1. Create the repo under the `unblockedgamesclassroom` org with the
   next number. Never reuse a retired number, and never name it after
   a site path.
2. Copy in `migrate.py`, `.github/workflows/migrate.yml`, `.nojekyll`,
   `.gitignore`, and this README; create a fresh `games-manifest.json`
   containing only the games assigned to the new repo.
3. Enable GitHub Pages (Settings → Pages → `main` / root) and confirm
   the workflow has `contents: write` permission (declared in the
   workflow file).
4. Push; the workflow migrates the manifest's games. Verify the
   report, play-test, then point those games' iframes at
   `/classroom-games-2/<slug>/`.

## Running locally

```sh
python3 migrate.py --manifest games-manifest.json --out . --report report.json
python3 migrate.py --only run-3,cookie-clicker   # subset
python3 migrate.py --force                       # re-download everything
```

## Migration v2 (2026-12-15)

Run 49427757321 captured only 2,039/3,983 files. Diagnosis: OpenFL/Haxe
games embed the asset manifest as unquoted serialized text
(`img%2Fmenu%2FAngel.pngR2i...`), Construct 2 loads `data.js` by fixed
name, flag/locale filenames are template-built, audio is extension-less
or `.wav` in code but `.m4a`/`.ogg` on disk, Unity 2019 config uses
`*Url` keys, and minified-code fragments polluted the 404 list.

v2 (`migrate.py`) adds: linear unquoted-token scan (regex backtracks
catastrophically on minified JS — do not reintroduce), template/concat
expansion from in-file code lists, engine seed probes (Construct
data.js/data.json, Unity loader siblings, Godot executable siblings),
audio/image extension swaps on 404, observed-directory retry for
bare filenames, dir-prefix x bare-filename (Babylon scenes), garbage
filter, per-game caps (2,000 files / 600 dir-retry probes), entry-point
alternatives, disk pre-scan merge (never deletes existing repo files),
and `--skip chrome-dino,tunnel-rush` default for already-complete games.
Report adds `engine_guess`, `complete_by_count`, `source_missing`.

Sample validation (local, /tmp): run-3 326/344 files 17.6/18.8MB,
guess-the-flag 253/257, snake 54/58, soccer-bros-2 113/163 files
11.6/12.8MB, drift-boss 31/73 files 10.1/11.9MB (sprite names are atlas
frame keys, not files; remaining expected files appear unreferenced in
the prefix). File-count completeness may stay unreachable where the
manifest counts dead files; byte coverage + live play test decide swaps.

Uniqueness rule (Sameer, 2026-12-15): this migration copies only game
FILES from the project's own R2 catalog. It never copies page content,
design, or copy from unblockedgamesclassroom.com; github.io pages stay
unique per plan.

Daily add 2026-12-15: aground (610 files) + 1v1-lol (17 files) appended
to the manifest. Crawler fixes in the same push: query-string script srcs
(`./Aground.js?version=...`) were rejected by the garbage filter, and
`UnityLoader.instantiate(container, "get.json")` config JSON was not
discovered. Local validation: aground 608/610 files, 1v1-lol 15/17.

Daily add 2026-12-16: temple-run-2 (139 files, req_7d 1444) + spelunky
(231 files, req_7d 852) appended to the manifest. Both play-tested to
gameplay at the R2 source index.html before adding. Local crawler check:
temple-run-2 52/139 files 19.1/29.7MB, spelunky 19/231 files 11.0/23.1MB
(missing counts are largely variant/dead files; live GitHub play-test decides).

Update 2026-12-16: temple-run-2 + spelunky GitHub copies stalled/hung in
two browser play-tests (splash/black canvas, source copies play fine), so
they were NOT published on the site. Replaced in the manifest by brotato
(8 files, req_7d 523, core Godot files complete locally 7/8) + real-car-driving
(17 files, req_7d 457, local crawl 17/17 files, 51.2/51.2MB). Repo actual
size ~505MB before this add, so both fit classroom-games under the 800MB target.

Update 2026-12-16 (2): brotato play-verified on GitHub (arena gameplay).
real-car-driving stalled at ~85% loading in two tests even after restoring
original unityweb files (commit 3d703c9), so NOT published; replaced by
wacky-flip (12 files, req_7d 373, local crawl 12/12 files).

Daily add 2026-12-17: basket-bros-27 (128 files, req_7d 4116, local crawl
107/128 files 20.4/21.8MB) + geometry-dash-lite (37 files, req_7d 423).
Jumbo Mario (req_7d 1464) skipped: its resources/Jumbo Mario.cch on R2 is a
10-byte stub and the crawler finds only 4/138 files, so the GitHub copy
would not play. Geometry Dash Lite stores its Unity data as split
.part1/.part2 files merged at runtime (fileMergerConfig); migrate.py now
discovers those parts (and DATA_FILE/DATA_PARTS 0-indexed parts), local
crawl 14/37 files 31.4/54.9MB with all core parts present. Live GitHub
play-test decides publishing.
