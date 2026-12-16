"""Relative-depth driven room materials. CPU preview baseline, no implicit model downloads.

Depth is not metric or physically registered. Actual projector output requires a
measured camera-projector calibration and confidence masks.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import numpy as np

DEPTH_MODES = ("liquid_worlds", "spatial_memories", "human_reactor")


def normalize_relative_depth(depth: np.ndarray, *, near_is_high: bool = True) -> np.ndarray:
    d = np.asarray(depth, dtype=np.float32)
    if d.ndim != 2 or not d.size:
        raise ValueError("depth must be nonempty HxW")
    good = np.isfinite(d)
    if not np.any(good):
        return np.zeros_like(d)
    lo, hi = np.percentile(d[good], (2, 98))
    if hi - lo < 1e-6:
        return np.zeros_like(d)
    x = np.clip((np.where(good, d, lo) - lo) / (hi - lo), 0, 1)
    if not near_is_high:
        x = 1 - x
    x[~good] = 0
    return x.astype(np.float32)


@dataclass
class RelativeDepthState:
    alpha: float = .23
    max_jump: float = .48
    previous: np.ndarray | None = None

    def update(self, depth: np.ndarray) -> np.ndarray:
        x = np.asarray(depth, dtype=np.float32)
        if x.ndim != 2 or not np.isfinite(x).all():
            raise ValueError("normalized depth must be finite HxW")
        x = np.clip(x, 0, 1)
        if self.previous is None or self.previous.shape != x.shape:
            self.previous = x.copy()
        else:
            stable = np.abs(x - self.previous) <= self.max_jump
            weight = np.where(stable, self.alpha, 1.0)
            self.previous = self.previous * (1.0 - weight) + x * weight
        return self.previous.copy()

    def reset(self) -> None:
        self.previous = None


def synthetic_room_depth(height: int, width: int) -> np.ndarray:
    """Analytic tunnel for smoke tests; NOT a sensed room."""
    if height <= 1 or width <= 1:
        raise ValueError("invalid size")
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    x = (x / (width - 1) - .5) * 2
    y = (y / (height - 1) - .5) * 2
    return np.clip(np.maximum(np.abs(x) * .78, np.abs(y) * .94), 0, 1)


def compose_depth_world(rgb: np.ndarray, depth: np.ndarray, *,
                        mode: str = "liquid_worlds", time_s: float = 0.0,
                        energy: float = .5) -> np.ndarray:
    if mode not in DEPTH_MODES:
        raise ValueError(mode)
    rgb = np.asarray(rgb)
    d = np.asarray(depth, dtype=np.float32)
    if rgb.ndim != 3 or rgb.shape[-1] != 3 or rgb.shape[:2] != d.shape:
        raise ValueError("RGB and depth resolution mismatch")
    if not np.isfinite(d).all() or not math.isfinite(time_s):
        raise ValueError("nonfinite input")
    d = np.clip(d, 0, 1)
    h, w = d.shape
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x = (x / max(w - 1, 1) - .5) * 2
    y = (y / max(h - 1, 1) - .5) * 2
    edge = np.clip((np.abs(np.diff(d, axis=0, prepend=d[:1])) +
                    np.abs(np.diff(d, axis=1, prepend=d[:, :1]))) * 8, 0, 1)
    if mode == "liquid_worlds":
        phase = 16 * d + 4 * x - 3 * y + 1.1 * time_s
        caustic = np.maximum(np.sin(phase + 1.5 * np.sin(y * 11 + time_s * .4)), 0) ** 12
        light = (edge * .8 + caustic * .38) * (.3 + .7 * d)
        color = np.stack((.15 + .8 * caustic, .68 + .2 * d, 1 - .18 * d), axis=-1)
    elif mode == "spatial_memories":
        ridges = np.maximum(np.cos(40 * d + 3 * y - .8 * time_s), 0) ** 24
        light = (edge * .9 + ridges * .60) * (.23 + .77 * d)
        color = np.ones((h, w, 3), dtype=np.float32)
    else:
        lum = rgb.astype(np.float32).mean(axis=2) / 255
        contrast = np.abs(lum - (np.roll(lum, 1, 0) + np.roll(lum, 1, 1)) * .5)
        pulses = np.maximum(np.sin(24 * d - time_s * 2.5), 0) ** 20
        light = (edge * .55 + contrast * 3 + pulses * .28) * (d > .27)
        color = np.stack((1 - d * .08, .12 + .78 * d, .77 + .2 * d), axis=-1)
    if float(np.ptp(d)) < 1e-6:
        light *= 0.0  # no invented glow in empty/no-signal frame
    light = np.clip(light * (.65 + np.clip(energy, 0, 1) * 1.1), 0, 1)
    return np.rint(np.clip(color * light[..., None], 0, 1) * 255).astype(np.uint8)


@lru_cache(maxsize=2)
def _local_depth_pipeline(path: str, device: int):
    from transformers import pipeline
    return pipeline("depth-estimation", model=path, device=device, trust_remote_code=False)


def depth_anything_v2_small(image_rgb: np.ndarray, *, local_model_path: str) -> np.ndarray:
    """Use installed Apache-2.0 Small; no model or data downloaded implicitly."""
    folder = Path(local_model_path).expanduser().resolve()
    if not folder.is_dir():
        raise FileNotFoundError("Install Depth Anything V2 Small locally first")
    try:
        import torch
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("Optional model requires torch transformers pillow") from exc
    pred = _local_depth_pipeline(str(folder), 0 if torch.cuda.is_available() else -1)(
        Image.fromarray(np.asarray(image_rgb, dtype=np.uint8))
    )["predicted_depth"]
    raw = np.asarray(pred.squeeze().cpu(), dtype=np.float32)
    return normalize_relative_depth(raw, near_is_high=True)


def warp_material_to_projector(camera_rgb: np.ndarray, camera_to_projector: np.ndarray,
                               projector_shape: tuple[int, int],
                               valid_camera_mask: np.ndarray) -> np.ndarray:
    """Planar camera->projector warp, explicitly requiring a measured H + validity mask.

    Invalid regions remain black. Not a depth-aware 3D or physical calibration algorithm.
    """
    import cv2
    image = np.asarray(camera_rgb)
    mask = np.asarray(valid_camera_mask)
    matrix = np.asarray(camera_to_projector, dtype=np.float64)
    h, w = map(int, projector_shape)
    if (image.ndim != 3 or image.shape[2] != 3 or mask.shape != image.shape[:2]
            or matrix.shape != (3, 3) or not np.isfinite(matrix).all()
            or abs(float(np.linalg.det(matrix))) < 1e-12 or h < 1 or w < 1):
        raise ValueError("invalid image, mask, homography or projector dimensions")
    out = cv2.warpPerspective(image, matrix, (w, h), flags=cv2.INTER_LINEAR,
                               borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
    valid = cv2.warpPerspective((mask > .5).astype(np.uint8), matrix, (w, h),
                                flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT,
                                borderValue=0)
    out[valid == 0] = 0
    return out
