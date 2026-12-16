import numpy as np
import pytest

from projection_mapping.depth_room import (
    DEPTH_MODES, RelativeDepthState, compose_depth_world,
    normalize_relative_depth, synthetic_room_depth,
)


def test_depth_nonfinite_and_constant():
    depth = np.linspace(0, 1, 100, dtype=np.float32).reshape(10, 10)
    depth[0, 0] = np.nan
    depth[-1, -1] = np.inf
    normalized = normalize_relative_depth(depth)
    assert normalized.shape == depth.shape and np.isfinite(normalized).all()
    assert normalized[0, 0] == 0 and normalized[-1, -1] == 0
    assert normalized[5, 5] > normalized[2, 2]
    assert not normalize_relative_depth(np.ones((3, 3))).any()
    assert not normalize_relative_depth(np.full((3, 3), np.nan)).any()
    assert normalize_relative_depth(np.arange(4).reshape(2, 2),
                                    near_is_high=False)[0, 0] == 1


def test_temporal_filter_and_reset():
    f = RelativeDepthState(alpha=.25, max_jump=.5)
    a = np.full((4, 4), .2, dtype=np.float32)
    np.testing.assert_allclose(f.update(a), .2)
    np.testing.assert_allclose(f.update(a + .2), .25)
    np.testing.assert_allclose(f.update(a + .8), 1.)
    f.reset()
    np.testing.assert_allclose(f.update(a), .2)


def test_modes_are_deterministic_and_have_nonzero_detail():
    depth = synthetic_room_depth(40, 64)
    rgb = np.zeros((40, 64, 3), dtype=np.uint8)
    assert 0 <= depth.min() < depth.max() <= 1
    for mode in DEPTH_MODES:
        rendered = compose_depth_world(rgb, depth, mode=mode, time_s=1.3)
        assert rendered.shape == rgb.shape and rendered.dtype == np.uint8
        assert rendered.max() > 0
        np.testing.assert_array_equal(
            rendered, compose_depth_world(rgb, depth, mode=mode, time_s=1.3))


def test_black_floor_and_reject_invalid_inputs():
    rgb = np.zeros((8, 8, 3), dtype=np.uint8)
    flat = np.zeros((8, 8), dtype=np.float32)
    assert not compose_depth_world(rgb, flat).any()
    with pytest.raises(ValueError):
        compose_depth_world(rgb, np.zeros((7, 8)))
    with pytest.raises(ValueError):
        compose_depth_world(rgb, flat, mode="invalid")
    with pytest.raises(ValueError):
        compose_depth_world(rgb, flat, time_s=float("nan"))


def test_warp_requires_valid_measured_mask_and_blacks_outside():
    from projection_mapping.depth_room import warp_material_to_projector
    pytest.importorskip("cv2")
    rgb = np.full((5, 5, 3), 200, np.uint8)
    valid = np.zeros((5, 5), np.float32)
    valid[1:4, 1:4] = 1
    warped = warp_material_to_projector(rgb, np.eye(3), (5, 5), valid)
    assert warped[0, 0].tolist() == [0, 0, 0]
    assert warped[2, 2].tolist() == [200, 200, 200]
    with pytest.raises(ValueError):
        warp_material_to_projector(rgb, np.zeros((3, 3)), (5, 5), valid)
