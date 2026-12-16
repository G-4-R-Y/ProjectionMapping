# Track — Room Skin / Spatially Locked Generation

## North star
Change the apparent material/semantics of walls, furniture, plants, doors and ceilings while preserving their physical geometry and spatial identity over time.

## 2026-12-16 depth-aware visual research

A new **local preview baseline** (`depth_room.py`, `experiments/37_depth_reactive_room.py`) provides safe synthetic geometry and optionally local Depth Anything V2 Small relative depth for stills/webcam; three CPU proof-of-art material modes (Liquid Worlds, Spatial Memories, Human Reactor), temporal smoothing and black-floor handling. Local tests pass isolated synthetic fixtures; end-to-end model execution and real-camera/projector hardware are untested. It does NOT supply true metric geometry or physically calibrated depth occlusion. The camera-to-projector registration, surface IDs, segmentation and GPU material pass are next. Reference: [Reactive Room](../REACTIVE_ROOM.md).

## Current state
- Optical-flow advection, temporal blending and physical-edge locking primitives.
- Standalone Room Skin experiment with camera path and procedural fallback.
- Structured-light and calibration infrastructure exist separately but are not yet fully fused into Room Skin.

## Quality ladder
- **Prototype:** camera-driven texture feedback.
- **Usable:** stable advection and edge lock on a static scene.
- **Polished:** calibrated projector coordinates, clean masks, surface-specific presets.
- **Advanced:** depth/normal/semantic controls, canonical surface coordinates, neural semantic keyframes.
- **Ridiculous:** persistent room materials, depth-aware occlusion, learned relighting/appearance control, multi-surface effect graph with camera-feedback correction.

## Open problems
- Room Skin still needs real fixed-room calibration data.
- Camera/projector mapping and surface masks are not yet first-class inputs to the runtime.
- No canonical/object-space material coordinate system.
- No direct diffusion keyframe injection yet.

## Next queue
1. Capture and validate real structured-light bundle for the target wall/room.
2. Generate validity masks and camera<->projector dense maps.
3. Lock camera exposure/white balance and save room reference frames.
4. Feed calibration maps into Room Skin so feedback/advection runs in projector coordinates.
5. Add wall/ceiling/furniture semantic masks and independent material presets.
6. Add depth/edge/normal conditioning and neural semantic keyframes.
7. Add room-surface temporal metrics and automatic drift reset.
8. Evaluate geometry-guided relighting/material models only after calibrated baseline.

## Metrics
Registration error, edge drift over time, temporal flicker, reset frequency, surface-mask leakage, display/inference FPS, setup/calibration time.
