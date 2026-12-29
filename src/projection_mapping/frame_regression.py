"""Offline byte-frame QA; no camera, graphics context, or perceptual claims."""
from __future__ import annotations

import numpy as np


def _validate(frame: np.ndarray) -> None:
    if (not isinstance(frame, np.ndarray) or frame.dtype != np.uint8
            or frame.ndim != 3 or frame.shape[2] != 3 or min(frame.shape[:2]) == 0):
        raise ValueError("expected a nonempty H x W x 3 uint8 frame")


def _threshold(value: int) -> None:
    if type(value) is not int or not 0 <= value <= 255:
        raise ValueError("threshold must be an integer in [0, 255]")


def frame_stats(frame: np.ndarray, *, black: int = 4) -> dict[str, float]:
    """Channel-order-independent digital black coverage and peak code value."""
    _validate(frame)
    _threshold(black)
    peak = frame.max(axis=2)
    return {"black_fraction": float(np.mean(peak <= black)),
            "peak_code": float(peak.max())}


def compare_frames(reference: np.ndarray, candidate: np.ndarray, *,
                   black: int = 4, bright: int = 200) -> dict[str, float | None]:
    """Compare aligned RGB/BGR frames in byte space, not linear light.

    Black leakage and lost highlights are conditional on reference pixels;
    absent reference regions return None rather than an artificial pass.
    The caller owns registration, capture exposure and matching scene time.
    """
    _validate(reference)
    _validate(candidate)
    _threshold(black)
    _threshold(bright)
    if black >= bright or reference.shape != candidate.shape:
        raise ValueError("require matching frame shapes and black < bright")
    ref_peak = reference.max(axis=2)
    new_peak = candidate.max(axis=2)
    dark = ref_peak <= black
    lit = ref_peak >= bright
    delta = np.abs(candidate.astype(np.int16) - reference.astype(np.int16))
    return {
        "mean_absolute_code_error": float(delta.mean()),
        "p95_pixel_max_error": float(np.percentile(delta.max(axis=2), 95)),
        "black_leak_fraction": float(np.mean(new_peak[dark] > black)) if dark.any() else None,
        "lost_highlight_fraction": float(np.mean(new_peak[lit] < bright)) if lit.any() else None,
    }
