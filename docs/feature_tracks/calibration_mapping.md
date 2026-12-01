# Track — Calibration / Projection Mapping

## North star
A projector/camera system that can be set up repeatably, knows where every valid projector pixel lands in camera/room coordinates, supports moving targets later, and can scale to multiple projectors.

## Current state
- Grid/checker/ramp test patterns.
- Gray-code + phase-shift generation/decoding primitives.
- Homography estimation and warping.
- Structured-light capture bundle tooling.
- Camera abstraction and fullscreen projector path.

## Quality ladder
- **Prototype:** manually placed fullscreen output.
- **Usable:** planar homography + structured-light capture.
- **Polished:** dense correspondences, confidence masks, lens correction, exposure lock, repeatable QA.
- **Advanced:** dynamic target tracking/prediction and automatic projector calibration.
- **Ridiculous:** multi-projector self-calibration, edge blending, occlusion-aware projector assignment and quantified low-latency moving-object registration.

## Open problems
- Real-room dense correspondence still needs validation.
- Display placement still has fixed-layout assumptions in some paths.
- Camera intrinsics/distortion and timing are not yet characterized.
- No dynamic motion-to-photon prediction loop.

## Next queue
1. Real structured-light capture on fixed projector/camera pair.
2. Dense map confidence + hole filling + visual QA.
3. Lens calibration/undistortion and exposure/gain/WB locks.
4. Projector capability/display enumeration and latency-flash test.
5. Persist calibration metadata with every capture/run.
6. Measure end-to-end motion-to-photon latency.
7. Add planar moving-target tracker + predictive homography.
8. Add pose/body target registration for Cyber Mage projection-on-body experiments.
9. Multi-projector alignment/edge-blend after single-projector metrics are solid.

## Metrics
Reprojection error, dense-map confidence/coverage, moving-target registration error vs speed, motion-to-photon latency p50/p95, calibration time and repeatability.

## 2026-12-01 research candidate: synthetic ground-truth QA
[FACADE](https://github.com/RobotWhiteBread/FACADE-dev) (MIT, Dec 1 robust pose and projector-window commits) illustrates a virtual room with known projector/camera geometry, outlier-resistant pose, structured-light decode and radiometry. Its published errors are simulated, not physical validation. Before adding new dependencies, plan an independent synthetic fixture using our existing Gray-code/homography path: known planar and multiface geometry, pixel correspondences, outliers, coverage, per-plane and holdout reprojection error; then physical holdout points with the real rig. Defer full browser renderer and remote/model bridge. [Dec 1 sweep](../research_sweeps/2026-12-01.md).
