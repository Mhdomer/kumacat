# KumaCat v5 Future Enhancements

Tracked ideas for KumaCat v2.1+ on Noctalia v5 (Luau).

## 1. Quick Search & Category Filter in Runner Gallery
- Add a compact search input (`ui.input`) or 3 quick filter tabs (`All`, `Animals`, `Fun & Color`) directly above the 43-runner grid in `kumacat_panel.luau`.
- Makes jumping to specific runners (`Dolphin`, `Shiba Inu`, `Wankel Engine`, `Flash Cat`) instant without scrolling.

## 2. Click-to-Switch Drive Metric on the Telemetry Strip
- Make the `CPU`, `RAM`, and `GPU` stat cells in the HUD telemetry strip clickable (`onClick`).
- Clicking a cell immediately switches which telemetry stream drives the runner's pace, persisted via `noctalia.pluginDataDir()` + `noctalia.state` (using the same `value|baseConfig` sync pattern used for `selected_runner.txt` so Settings always stays authoritative when changed).

## 3. Random Runner ("Shuffle") Button
- Add a compact shuffle icon button next to the Settings gear in the panel header.
- Clicking it selects a random runner from the 43 available runners and updates both the bar widget and gallery highlight immediately.

## 4. Deferred v4 Parity Features (Add Later If Needed)
- **Process Radar (Top 3 CPU Hogs):** Show the top 3 CPU processes in the HUD panel with Refresh and optional SIGTERM kill action (note: requires declaring `ps`/`kill` subprocess usage in the PR attestation if shipped to `noctalia-dev/community-plugins`).
- **Designer Credits & Pause/Resume:** Runner designer attribution line, live frame tick (`ms`), and a Pause/Resume toggle in the panel.
