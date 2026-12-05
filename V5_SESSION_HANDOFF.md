# KumaCat Noctalia v5 (v2.0.0) Session Handoff & Technical Context

Date: 2026-12-05
Noctalia runtime tested: `noctalia v5.6.0` (CachyOS Linux, Niri Wayland)
Upstream store repo: `/mnt/data/Projects/community-plugins` (branch `feat/kumacat-v2`, based on `upstream/main` commit `875b5607`)
Local mirror in this repo: `/mnt/data/Projects/kumacat/noctalia-v5/`
Font & asset build script: `/mnt/data/Projects/kumacat/scripts/build_kumacat_assets.py`

## 1. Why v1.0.0 Felt Broken After Upgrading to Noctalia v5
- **Only 3 runners shipped:** `community-plugins` CI enforces `MAX_PLUGIN_FILES = 200`. V4 had 44 runners across 482 PNGs (2.0 MB), so v1.0.0 only bundled `flash-cat`, `cat-tail`, and `classic-cat`.
- **Settings were hidden/weird:** All settings in v1.0.0 `plugin.toml` were placed under `[[widget.setting]]` instead of root `[[setting]]`. Opening **Settings -> Plugins -> KumaCat** or clicking the gear icon in the panel (`noctalia.openSettings()`) opened an empty plugin settings screen because widget settings only appear under **Bar -> Widget -> KumaCat**.
- **Missing v4 settings parity:** No `CPU Temp` drive metric, no `speed_multiplier`, no `sleep_enabled` toggle / 12s grace period (caused sleep flickering), no `enable_overheat_alert`, and only 2 color modes instead of 6.
- **PR #1333 review note from ItsLemmy:** `LICENSE` only included the short Apache-2.0 notice instead of the full Apache-2.0 text required by section 4(a).

## 2. Architecture Built for KumaCat v2.0.0
- **43 Runners under 81 total files** (`pixel-cat` removed per Omar's request; default runner is `classic-cat`):
  - **37 monochrome runners** (314 glyphs) compiled into a single TrueType vector font: `fonts/kumacat-v2.ttf` (125 KB, Unicode PUA `U+E000..U+E139`, family `KumaCatV2`). Scales crisply at any `cat_size` and supports all 6 color modes (`theme`, `primary`, `white`, `error`, `rainbow`, `custom`).
  - **6 full-color sprite packs** bundled as PNG frames (71 files): `dojo-panda`, `flash-cat`, `light-stick-dance`, `spinning-bonfire`, `uhooi`, `wall-breaker`, plus `runners/sleep.png`.
  - Shared catalog module: `runners_data.luau`, loaded by both `kumacat.luau` and `kumacat_panel.luau` via `require("./runners_data.luau")`.
- **Root `[[setting]]` in `plugin.toml`:** All 12 settings moved to root `[[setting]]` so `noctalia.openSettings()` and **Settings -> Plugins -> KumaCat** work directly and share config across widget and panel.
- **Minimal Antislop HUD (`kumacat_panel.luau`):**
  - Header: live animated runner (`32px`, auto-width so wide runners like `Cat's Tail` never overlap the title), runner name + single pace line (`Walking` / `Sleeping` / `Sprinting`), and Settings gear button. Unused Pet button removed.
  - Telemetry strip: compact 3-column strip (`CPU`, `RAM`, `GPU`) on `surface_container_low` where only the active drive metric gets the accent color.
  - Scrollable 3-column **Runners** gallery (`43 available`): flat borderless tiles on `surface_container_low`, with `primary_container` fill + `primary` border reserved strictly for the active runner.
- **Full Apache-2.0 License:** Complete SPDX Apache-2.0 text appended to `LICENSE` alongside MIT.

## 3. Bugs Encountered & Fixed During Live Testing on Noctalia v5.6.0
1. **Blank gallery tiles:** `ui.box({ height = 26, ... }, { preview })` dropped child elements because `ui.box` is a solid rectangle primitive in Noctalia v5. Fixed by using `ui.row({ height = 28, align = "center", justify = "center" }, { preview })`.
2. **Settings dropdown (`dolphin`) not taking effect:** Noctalia saved `runner_style = "dolphin"` in `~/.local/state/noctalia/settings.toml`, but `selected_runner.txt` (`double-crank`) blindly overrode `configRunnerStyle` on reload. Fixed by storing `selectedId|baseConfigId` in `selected_runner.txt`; on load, the gallery pick is only applied if `savedBase == currentConfigId`, and `onConfigChanged()` clears the override whenever Settings changes.
3. **Tofu boxes (`[E058]`) after rebuilding the font:** Overwriting `fonts/kumacat-runners.ttf` in place while Noctalia was running invalidated Skia's cached font handle under the old family name. Fixed by renaming to `fonts/kumacat-v2.ttf` (`KumaCatV2`). Remember to bump filename/family name if rebuilding the font while Noctalia is live.
4. **Gallery not scrolling:** `height = "content"` in `plugin.toml` prevented `ui.scroll` from bounding its viewport, and missing `key` on `ui.scroll` caused frame ticks to reset scroll state. Fixed with fixed `height = 480` in `plugin.toml`, `flexGrow = 1` on parent columns, and `ui.scroll({ key = "kumacat-gallery", flexGrow = 1, ... })`.
5. **Wide runner overlapping header title (`Cat's Tail`):** Fixed `width = 56` wrapper overflowed for wide 2.78:1 sprites. Fixed by rendering `previewNode` directly in the header `ui.row` at `32px`.

## 4. Local Live-Testing Setup & Next Steps to Ship PR
- Local dev source is currently registered on Noctalia v5.6.0:
  - Symlink: `/tmp/kumacat-dev/kumacat -> /mnt/data/Projects/community-plugins/kumacat`
  - Source: `noctalia msg plugins source add kumacat-dev path /tmp/kumacat-dev`
  - Active entry: `mhdomer/kumacat [kumacat-dev] 2.0.0 enabled`
  - To reload after edits: `noctalia msg plugins disable mhdomer/kumacat && sleep 1 && noctalia msg plugins enable mhdomer/kumacat`
  - To remove dev source after PR merges: `noctalia msg plugins source remove kumacat-dev`
- To rebuild `fonts/kumacat-v2.ttf` and `runners_data.luau`:
  ```bash
  uv run --with fonttools --with pillow python3 /mnt/data/Projects/kumacat/scripts/build_kumacat_assets.py
  ```
- To lint before pushing:
  ```bash
  noctalia plugins lint /mnt/data/Projects/community-plugins/kumacat
  ```
- To push & open the PR to `noctalia-dev/community-plugins`:
  ```bash
  git -C /mnt/data/Projects/community-plugins push -u origin feat/kumacat-v2
  ```
  Then open a PR from `Mhdomer:feat/kumacat-v2` into `noctalia-dev:main` filling out `.github/PULL_REQUEST_TEMPLATE.md` (note: only filesystem write is `selected_runner.txt` inside `noctalia.pluginDataDir()`, zero subprocesses, zero network calls).
