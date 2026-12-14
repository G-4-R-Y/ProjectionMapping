"""Offline spatial point-budget baseline; not a Gaussian splat renderer."""
from __future__ import annotations

import numpy as np

MAX_INPUT_POINTS = 1_000_000


def spatial_point_indices(xyz: np.ndarray, budget: int, *, max_depth: int = 8) -> np.ndarray:
    """Return original indices, ordered by input, for a bounded cubic voxel LOD.

    Choose the finest dyadic grid (up to max_depth) whose occupied cells fit
    budget; keep the first point in each cell. No coordinates/colors are
    synthesized. Across budgets the selected sets are nested. Sparse clouds
    can substantially underfill the budget; this is an offline QA baseline.
    """
    if type(budget) is not int or budget < 1:
        raise ValueError("budget must be a positive integer")
    if type(max_depth) is not int or not 0 <= max_depth <= 10:
        raise ValueError("max_depth must be an integer in [0, 10]")
    points = np.asarray(xyz)
    if points.ndim != 2 or points.shape[1] != 3:
        raise ValueError("xyz must have shape (N, 3)")
    if len(points) > MAX_INPUT_POINTS:
        raise ValueError("point count exceeds offline baseline limit")
    if points.dtype.kind not in "fiu":
        raise ValueError("xyz must contain real numbers")
    points = points.astype(np.float64, copy=False)
    if not np.isfinite(points).all():
        raise ValueError("xyz must be finite")
    if len(points) <= budget:
        return np.arange(len(points), dtype=np.int64)

    # Scale first to avoid overflow when subtracting extreme finite coordinates.
    magnitude = np.abs(points).max()
    scaled = points / magnitude if magnitude else points
    shifted = scaled - scaled.min(axis=0)
    extent = shifted.max()
    if extent == 0:
        return np.array([0], dtype=np.int64)
    side = 1 << max_depth
    cells = np.minimum((shifted / extent * side).astype(np.int64), side - 1)
    for depth in range(max_depth, -1, -1):
        shift = max_depth - depth
        grid = cells >> shift
        keys = (grid[:, 0] << (2 * depth)) | (grid[:, 1] << depth) | grid[:, 2]
        _, indices = np.unique(keys, return_index=True)
        if len(indices) <= budget:
            return np.sort(indices).astype(np.int64, copy=False)
    raise AssertionError("depth zero always fits a positive budget")
