# Reactive Room — depth-aware spatial experiences (2026-12-16)

**Status: experimental local preview only.** Not a calibrated projection-mapping runtime, not an inferred metric 3D room, and not a 60-FPS GPU renderer. No automatic model download, no new required dependency and no GitHub Actions.

## Native graphical application + setup wizard (December 16)

**Start the graphical app:** On Windows, double-click `ReactiveRoom.pyw` from the repository (Python installed), or use `projection-room` (after `python -m pip install -e .`)
or `python -m projection_mapping.reactive_room_desktop`. This launches a native Tk
control window, not Textual or a terminal interface. The visual preview opens in a
separate OpenCV window; a single-window GPU compositor is **not** implemented yet.

**Windows installer build:** On a Windows machine with CPython 3.12, run
`python scripts/build_reactive_room_windows.py`. The local/manual PyInstaller
one-dir build produces `dist/ReactiveRoom/ReactiveRoom.exe`, a **windowed**
application with no terminal. A Windows installer (MSI/Setup.exe), code signing,
and hardware validation are still future steps; no .exe is currently attached
to a GitHub release. The packaged wizard detects Python 3.12 and can
install official `Python.Python.3.12` through Windows Package Manager (WinGet)
when the user clicks **INSTALL / REPAIR DEPENDENCIES**. WinGet is itself a
prerequisite for that automatic bootstrap; the wizard explains the manual
python.org fallback if unavailable. The process has not been validated on Windows.
A later signed self-contained installer can remove the Python/WinGet dependency.

**First-launch setup** (explicit action in the GUI):
1. Calculates `RAM_LIMIT = max(0, min(8 GiB, physical RAM - 2 GiB))`.
   Assigns the worker a further 256 MiB less than the app-wide envelope to
   leave room for GUI/supervisor bookkeeping. Refuses to
   start model preview if the budget is below 1 GiB or physical RAM is unknown.
2. Creates a dedicated per-user virtualenv under the local application-data folder.
3. Installs CPU-only PyTorch from the official PyTorch CPU wheel index on
   Windows/Linux (standard torch on macOS), plus NumPy<2, OpenCV<4.12,
   Transformers<5, safetensors, Pillow, Hugging Face Hub and psutil from PyPI.
4. Optional full-stage checkbox additionally installs RTMLib/ONNX Runtime,
   ModernGL/glcontext, MIDI/OSC, SoundCard, trimesh and Textual. These packages
   alone do not implement realtime pose-to-shader routing.
5. Downloads only `config.json`, `preprocessor_config.json`,
   `model.safetensors` for Apache-2.0 Depth Anything V2 **Small**, pinned
   to revision `b4769fd619394250528294b658587285526fab1c`.
   No arbitrary remote model code or unsafe pickle checkpoints; `trust_remote_code=False`.
6. Selects Synthetic Demo, Bedroom Photograph, or Live Camera in the GUI;
   chooses one of the three preview looks and starts/stops an isolated worker.
   Personal bedroom frames remain on the device. Installation errors are logged
   to the per-user `installer.log`; preview errors go to `reactive-room-worker.log`.
   Closing the GUI cancels the current install command process tree.
   The model worker uses
   `HF_HUB_OFFLINE=1` at runtime, with GPU deliberately hidden in this
   conservative first profile.

**Memory safety:** On Windows the GUI attempts to assign the worker and its
descendants to a **kernel Job Object** with a job-memory limit and kill-on-close.
If this is disallowed by the host, the worker still monitors process-tree RSS
every 100ms and exits on violation (code 72). Linux/macOS use that watchdog.
Polling is **not a strict OS memory cap** and brief overshoots are possible.
The Tk GUI and installer subprocess are outside the worker's job limit, and
PyTorch CPU inference may be too slow on low-end hardware. No 60 FPS claim.

**Safety boundary:** Physical projector routing remains disabled. A webcam's
relative depth is insufficient to determine actual wall coordinates. The
existing calibration data still lacks validated camera-projector correspondences
on your room. Do not claim metric occlusion, accurate room surfaces, stable person
tracking, HDR color, or the absence of real-world light leakage until measured.

## Remaining next-stage delivery gates
- Test the WinGet Python bootstrap, and later ship a signed self-contained Windows installer.
- Integrate shared `MusicalSignals` and `TrackingState` with the GPU renderer.
- Add persistent wall/floor/furniture masks and camera-projector calibration QA.
- Port CPU materials to a persistent, hardware-measured GPU renderer and add
  true calibrated fullscreen output after a deliberate projector preflight.
- Record 60s on RTX 4050 and RTX 4080, with p95 FPS, RSS/VRAM, drift and black levels.

## Prototype implemented
- `depth_room.py`: robust relative-depth normalization, temporal filter with sudden-change rejection, analytic tunnel test geometry, three depth-dependent compositions with clean black floor.
- `experiments/37_depth_reactive_room.py`: synthetic room, photo or live webcam. Keys **1/2/3** switch between materials; **ESC/Q** closes and releases camera.
- `configs/features.d/reactive_room.toml`: safely exposes only the synthetic preview in `projection-ui`, not uncalibrated physical projector output.
- Four local numerical/contract tests, zero new core dependencies.

## Three visual materials
1. **Liquid Worlds** — caustic bands + depth-dependent glass contours. Research visual, not actual fluid simulation or calibrated room-surface texture.
2. **Spatial Memories** — monochrome layered depth ridges and moving contours; future geometry/point-cloud path is separate.
3. **Human Reactor** — depth-gated image-detail points. Not yet semantic person extraction, RTMPose or physically accurate occlusion.

## Depth model
Use Apache-2.0 **Depth Anything V2 Small**, checkpoint `depth-anything/Depth-Anything-V2-Small-hf`. Its **relative** inverse-depth output does not provide meters or a physically measured bedroom. The upstream project specifically licenses V2 Base/Large/Giant under **CC-BY-NC-4.0** and these are intentionally excluded. See https://github.com/DepthAnything/Depth-Anything-V2 and https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf.

For actual inference, install appropriate locally supported PyTorch, Transformers and Pillow versions in an isolated environment; put the Apache-2.0 Small model in an explicitly chosen local directory. The code sets `trust_remote_code=False` and never downloads weights automatically. On CPU inference may be slow.

## How to test
```bash
python -m pip install -e '.[vision,dev]'
python experiments/37_depth_reactive_room.py --synthetic
python -m pytest -q tests/test_depth_room.py

# Only after explicitly installing the Small checkpoint and optional dependencies:
python experiments/37_depth_reactive_room.py --image bedroom.jpg --model-dir ./models/depth-v2-small
python experiments/37_depth_reactive_room.py --camera 0 --model-dir ./models/depth-v2-small
```
No camera recording, upload or public server is created by this experiment. Camera use is opt-in and visibly local.

## What it takes to transform a real bedroom
1. **Calibration:** fixed projector + camera, locked exposure/intrinsics, structured-light capture, validity masks, physical marker reprojection test and confidence. Relative depth alone is insufficient.
2. **Persistent geometry:** separately identify walls, floor, ceiling, furniture, and people with stable IDs; optional actual RGB-D depth camera for metric occlusion, otherwise explicit relative-depth limitations.
3. **GPU compositor:** projectively registered masks and surface coordinates; port the prototype CPU materials to persistent ModernGL or WebGPU buffers, asynchronously update depth/segmentation at a lower rate with latest-frame-wins and GPU frame interpolation.
4. **Music:** attach the existing `MusicalSignals` tempo/phrases/energy to broad material deformation, not raw FFT noise.
5. **People:** integrate existing RTMPose `TrackingState` anchors with local depth masks; emit stable 3D-like points and occlude behind detected furnishings only when registration supports it.
6. **Safety:** default to clean blackout on stale frames / lost camera / calibration failures; separate debug preview from projector target; no cloud upload of private bedroom images.
7. **Promotion:** validate a 60-second capture at RTX 4050 (6 GiB) and RTX 4080 with frame p95, VRAM, spatial drift, brightness and black-floor measurements before claiming physical transformation.


## Planar projector-space warp helper

`warp_material_to_projector(camera_rgb, camera_to_projector, projector_shape, valid_camera_mask)`
accepts an explicitly measured 3x3 **camera-to-projector** homography, and a matching
camera-space confidence/validity mask. Pixels without correspondence are always black,
and singular/nonfinite transforms are rejected. It can be used after a measured
planar calibration; it is **not invoked by the default preview** and does not solve
nonplanar occlusion, metric depth, shadow compensation or multi-projector blending.
The valid mask/transform cannot be synthesized from a monocular relative-depth map.

## Deferred
- Licensed fluid kernel/ChromaGlass reuse until license compatibility verified.
- WorldWithin neural 3D world model: public weights, license and consumer VRAM not confirmed.
- Moonshine and larger engine adoption: current research/reference only.
- New hardware-specific claims: no real camera/projector rig has been exercised.
