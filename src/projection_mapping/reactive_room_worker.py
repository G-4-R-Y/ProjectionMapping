"""Resource-limited local Reactive Room graphics preview. No terminal interaction required."""
from __future__ import annotations

import argparse
import os
import threading
import time

def monitor_ram(limit: int, stopped: threading.Event) -> None:
    """Best-effort process-tree RSS guard. No OS hard quota is implied."""
    import psutil
    proc = psutil.Process()
    while not stopped.wait(.1):
        try:
            total = proc.memory_info().rss
            for child in proc.children(recursive=True):
                try:
                    total += child.memory_info().rss
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            if total > limit:
                os._exit(72)  # fail closed; OS releases camera and owned memory
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            os._exit(73)


def run() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--synthetic", action="store_true")
    src.add_argument("--image")
    src.add_argument("--camera", type=int)
    parser.add_argument("--model-dir")
    parser.add_argument("--mode", choices=("liquid_worlds", "spatial_memories", "human_reactor"),
                        default="liquid_worlds")
    parser.add_argument("--ram-limit-bytes", type=int, required=True)
    args = parser.parse_args()
    if args.ram_limit_bytes < 1024**3 or args.ram_limit_bytes > 8*1024**3:
        parser.error("Invalid memory budget")
    if not args.synthetic and not args.model_dir:
        parser.error("A local model directory is required")
    if args.camera is not None and not 0 <= args.camera <= 8:
        parser.error("Camera index out of range")

    import cv2
    import numpy as np
    from projection_mapping.depth_room import (
        DEPTH_MODES, RelativeDepthState, compose_depth_world,
        depth_anything_v2_small, synthetic_room_depth,
    )

    # Fixed low-memory preview size; not a projector/display backend.
    width, height = 480, 270
    cv2.setNumThreads(2)
    size = width, height
    capture = None
    stop = threading.Event()
    threading.Thread(target=monitor_ram, args=(args.ram_limit_bytes, stop),
                     daemon=True, name="RAM guard").start()
    start = time.monotonic()
    mode = args.mode
    filtered = RelativeDepthState()
    last_depth = None
    last_infer = 0.0
    if args.image:
        image = cv2.imread(args.image, cv2.IMREAD_COLOR)
        if image is None:
            raise FileNotFoundError(args.image)
        image = cv2.cvtColor(cv2.resize(image, size), cv2.COLOR_BGR2RGB)
    elif args.camera is not None:
        capture = cv2.VideoCapture(args.camera)
        if not capture.isOpened():
            capture.release()
            raise RuntimeError("Camera unavailable")
    else:
        image = np.zeros((height, width, 3), np.uint8)

    cv2.namedWindow("Reactive Room — local preview", cv2.WINDOW_NORMAL)
    try:
        while True:
            now = time.monotonic()
            if capture is not None:
                ok, frame = capture.read()
                if not ok:
                    break
                image = cv2.cvtColor(cv2.resize(frame, size), cv2.COLOR_BGR2RGB)
            if args.synthetic:
                depth = synthetic_room_depth(height, width)
            elif last_depth is None or now - last_infer > .45:
                # Deliberately low inference rate while the UI remains responsive.
                depth = depth_anything_v2_small(image, local_model_path=args.model_dir)
                if depth.shape != (height, width):
                    depth = cv2.resize(depth, size)
                last_depth = depth
                last_infer = now
            else:
                depth = last_depth
            output = compose_depth_world(image, filtered.update(depth), mode=mode,
                                         time_s=now - start)
            cv2.putText(output, "UNCALIBRATED / PREVIEW ONLY",
                        (11, 20), cv2.FONT_HERSHEY_SIMPLEX, .43,
                        (170, 170, 170), 1, cv2.LINE_AA)
            cv2.imshow("Reactive Room — local preview",
                       cv2.cvtColor(output, cv2.COLOR_RGB2BGR))
            key = cv2.waitKey(1) & 255
            if key in (27, ord("q")):
                break
            if ord("1") <= key <= ord("3"):
                mode = DEPTH_MODES[key - ord("1")]
            time.sleep(.025)
    finally:
        stop.set()
        if capture is not None:
            capture.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    run()
