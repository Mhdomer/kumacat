# KumaCat v5 Future Enhancements

## Shipped in v2.1.0
- [x] Quick Search (`ui.input`) & Category Filter (`All` / `Animals` / `Fun & Color`) in the Runner Gallery.
- [x] Click-to-Switch Drive Metric on the CPU / RAM / GPU telemetry strip (persisted via `selected_metric.txt`).
- [x] Random Runner ("Shuffle") button in the HUD header.
- [x] Keep active runner frame 1 during 0-FPS idle sleep instead of swapping to a sitting cat icon.

## Deferred v4 Parity Features (Add Later If Needed)
- **Process Radar (Top 3 CPU Hogs):** Show the top 3 CPU processes in the HUD panel with Refresh and optional SIGTERM kill action (requires declaring `ps`/`kill` subprocess usage in the PR attestation if shipped to `noctalia-dev/community-plugins`).
- **Designer Credits & Pause/Resume:** Runner designer attribution line, live frame tick (`ms`), and a Pause/Resume toggle in the panel.
