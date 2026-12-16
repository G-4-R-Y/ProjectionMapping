"""Local uncalibrated depth-world preview; 1/2/3 changes material, ESC exits.

Synthetic smoke: python experiments/37_depth_reactive_room.py --synthetic
Bedroom photo: python experiments/37_depth_reactive_room.py --image room.jpg --model-dir ./models/depth-v2-small
Live webcam: python experiments/37_depth_reactive_room.py --camera 0 --model-dir ./models/depth-v2-small
"""
from __future__ import annotations

import argparse
import time
import numpy as np
from projection_mapping.depth_room import (
    DEPTH_MODES, RelativeDepthState, compose_depth_world,
    depth_anything_v2_small, synthetic_room_depth,
)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--synthetic", action="store_true")
    source.add_argument("--image", type=str)
    source.add_argument("--camera", type=int)
    ap.add_argument("--model-dir", type=str)
    ap.add_argument("--mode", choices=DEPTH_MODES, default="liquid_worlds")
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--height", type=int, default=360)
    args = ap.parse_args()
    if (args.image or args.camera is not None) and not args.model_dir:
        ap.error("--model-dir is required for camera/photo; no auto download")
    if not (64 <= args.width <= 1920 and 64 <= args.height <= 1080):
        ap.error("invalid preview dimensions")
    import cv2
    size = (args.width, args.height)
    capture = None
    if args.image:
        bgr = cv2.imread(args.image)
        if bgr is None:
            raise FileNotFoundError(args.image)
        still = cv2.cvtColor(cv2.resize(bgr, size), cv2.COLOR_BGR2RGB)
    elif args.camera is not None:
        capture = cv2.VideoCapture(args.camera)
        if not capture.isOpened():
            raise RuntimeError("Webcam unavailable; check permissions")
    else:
        still = np.zeros((args.height, args.width, 3), np.uint8)
    state = RelativeDepthState()
    mode = args.mode
    started = time.monotonic()
    try:
        while True:
            if capture is None:
                rgb = still
            else:
                ok, raw = capture.read()
                if not ok:
                    raise RuntimeError("Camera frame unavailable")
                rgb = cv2.cvtColor(cv2.resize(raw, size), cv2.COLOR_BGR2RGB)
            if args.synthetic:
                depth = synthetic_room_depth(args.height, args.width)
            else:
                depth = depth_anything_v2_small(rgb, local_model_path=args.model_dir)
                if depth.shape != (args.height, args.width):
                    depth = cv2.resize(depth, size)
            frame = compose_depth_world(rgb, state.update(depth), mode=mode,
                                        time_s=time.monotonic() - started)
            cv2.putText(frame, "UNCALIBRATED PREVIEW / NOT PROJECTOR OUTPUT",
                        (10, 18), cv2.FONT_HERSHEY_SIMPLEX, .42, (100, 100, 100), 1)
            cv2.imshow("ProjectionMapping: Reactive Room Preview",
                       cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
            key = cv2.waitKey(1) & 255
            if key in (27, ord("q")):
                break
            if key in (ord("1"), ord("2"), ord("3")):
                mode = DEPTH_MODES[key - ord("1")]
    finally:
        if capture is not None:
            capture.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
