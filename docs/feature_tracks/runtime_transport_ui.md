# Track — Runtime / GPU Transport / Control Deck / Packaging

## North star
A reliable visual-performance appliance: one persistent control deck, clean child-process isolation, hot controls/presets, correct fullscreen placement, zero-stale-frame inference, measured GPU/latency behavior, and one-click platform-native distribution.

## Current state
- Textual TUI + modular feature registry/fragments.
- Child process tree isolation, persistent logs, GPU snapshots, cleanup.
- F11 fullscreen toggle in shared sink and ESC exit behavior.
- Latest-frame-wins async worker.
- Spout abstraction/diagnostics on Windows; fullscreen fallback elsewhere.
- PyInstaller onedir build tooling and manual/local packaging checks; GitHub Actions CI and desktop-build automation intentionally removed by 2026-10-27. Native installer polish incomplete.

## Quality ladder
- **Prototype:** launch Python scripts manually.
- **Usable:** TUI launches/kills/logs features safely. **Current.**
- **Polished:** proper monitor enumeration, live parameter IPC, preset banks, dependency/preflight UX, native installers.
- **Advanced:** zero/low-copy CUDA<->texture transport, stage timestamps, OSC/MIDI/phone control, compositor integration.
- **Ridiculous:** distributed multi-projector/session system with automatic recovery, recording/replay of performance state and deterministic benchmark captures.

## 2026-11-05 — Spatial Studio browser/desktop slice

- **Implemented on feature branch:** portable local-loopback read-only Python HTTP entrypoint + browser WebGL2 studio; static assets package with setuptools; manual Windows PyInstaller wrapper; import/clipboard, three primary preview lanes and tests. Not merged or hardware-validated until acceptance.
- Do not confuse this local studio with the existing Textual projector control plane. A public deployment may use only static assets, not arbitrary remote process launch.
- **Next:** real browser/shader screenshot test, Windows one-dir .exe build, polished projector/multi-monitor routing, live IPC with authentication and same-origin guards, backpressure and GPU point streaming, native shell evaluation.
- **Rust/C++ decision:** avoid wholesale rewrite. Profile Rust/wgpu point parsing/LOD or shared-texture transport before introducing another runtime; keep Python research/calibration/ML.

## 2026-12-16 Native Reactive Room operator

An opt-in desktop wizard and a small standalone worker now separate UI,
dependency setup, and visual inference. Windows one-dir packaging script
targets no-console .exe; requires CPython 3.12 for model environment setup.
Two memory defense layers: Windows Job Object when supported and process
RSS watchdog; CPU-only low-res profile is default. Full Windows build,
actual RAM peak measurements, projector routing, device/monitor enumeration
and a unified 3D GPU UI remain unvalidated. Avoid automatic GitHub Actions.

## Next queue
1. Replace `display * 1920` assumptions with real monitor enumeration/geometry.
2. Add live IPC for parameter changes without renderer restart.
3. Add preset save/load/A-B/morph and performance banks shared by features.
4. Add structured stage/status protocol so TUI shows model download/load/warmup/runtime progress consistently.
5. Add per-stage timestamp telemetry and p50/p95/p99 latency reports.
6. Validate Spout->TouchDesigner on Windows and count copies/readbacks.
7. Implement CUDA/shared-texture path if measurement justifies it.
8. Add standalone Linux installer/AppImage, Windows Setup.exe, polished macOS `.app`/DMG.
9. Add crash-safe last-run diagnostics and optional automatic safe-profile retry.

## Metrics
Launch time, crash recovery, stale process/GPU-context count, display FPS, copy count, capture->scanout latency, log completeness, setup clicks/time, installer success rate.
