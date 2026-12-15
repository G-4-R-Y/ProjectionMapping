import numpy as np

from projection_mapping.temporal import FlowTemporalStabilizer


def test_temporal_ingest_initial_keyframe():
    frame = np.full((20, 30, 3), 100, dtype=np.uint8)
    stabilizer = FlowTemporalStabilizer(30, 20)
    out = stabilizer.ingest_keyframe(frame)
    assert out.shape == frame.shape
    assert np.array_equal(out, frame)


def test_zero_flow_keeps_frame_stable():
    frame = np.zeros((20, 30, 3), dtype=np.uint8)
    frame[:, 10:15] = 255
    stabilizer = FlowTemporalStabilizer(30, 20)
    stabilizer.ingest_keyframe(frame)
    flow = np.zeros((20, 30, 2), dtype=np.float32)
    out = stabilizer.warp(flow)
    assert out is not None
    assert np.array_equal(out, frame)


def test_keyframe_blend_reduces_jump():
    stabilizer = FlowTemporalStabilizer(10, 10, keyframe_blend=0.5)
    stabilizer.ingest_keyframe(np.zeros((10, 10, 3), dtype=np.uint8))
    out = stabilizer.ingest_keyframe(np.full((10, 10, 3), 200, dtype=np.uint8))
    assert 90 <= int(out.mean()) <= 110
    assert stabilizer.stats.blend_residual > 0


def test_history_rejection_clears_disappeared_light_locally():
    old = np.zeros((4, 6, 3), dtype=np.uint8)
    old[:, 1] = [255, 0, 255]
    old[:, 4] = 40
    new = old.copy()
    new[:, 1] = 0
    new[:, 4] = 44
    legacy = FlowTemporalStabilizer(6, 4, 0.5)
    gated = FlowTemporalStabilizer(6, 4, 0.5, history_reject_threshold=0.4)
    for s in (legacy, gated):
        s.ingest_keyframe(old)
    a = legacy.ingest_keyframe(new)
    b = gated.ingest_keyframe(new)
    assert np.all(a[:, 1] > 0, where=old[:, 1] > 0)
    assert np.all(b[:, 1] == 0)
    assert np.all(b[:, 4] == 42)
    assert np.array_equal(a[:, 4], b[:, 4])
    assert b.dtype == np.uint8
    assert gated.stats.blend_residual == legacy.stats.blend_residual
    assert np.all(old[:, 1, 0] == 255)
    assert np.all(new[:, 4] == 44)


def test_history_rejection_has_smooth_transition():
    s = FlowTemporalStabilizer(4, 1, 0.5, history_reject_threshold=0.4)
    s.ingest_keyframe(np.zeros((1, 4, 3), dtype=np.uint8))
    new = np.repeat(np.array([40, 60, 80, 110], dtype=np.uint8)[None, :, None], 3, axis=2)
    out = s.ingest_keyframe(new)[0, :, 0]
    assert out[0] == 20
    assert 30 < out[1] < 60
    assert 40 < out[2] < 80
    assert out[3] == 110
    assert np.all(np.diff(out.astype(int)) > 0)


def test_history_rejection_first_frame_and_reset():
    s = FlowTemporalStabilizer(3, 2, history_reject_threshold=0.25)
    frame = np.full((2, 3, 3), 17, dtype=np.uint8)
    assert np.array_equal(s.ingest_keyframe(frame), frame)
    s.reset()
    assert np.array_equal(s.ingest_keyframe(255 - frame), 255 - frame)


def test_history_rejection_invalid_threshold():
    import pytest

    for value in (0, -0.1, 1.01, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="history_reject_threshold"):
            FlowTemporalStabilizer(3, 2, history_reject_threshold=value)


def test_history_rejection_alpha_one_is_current_frame():
    s = FlowTemporalStabilizer(3, 2, 1.0, history_reject_threshold=0.25)
    s.ingest_keyframe(np.full((2, 3, 3), 255, dtype=np.uint8))
    new = np.arange(18, dtype=np.uint8).reshape(2, 3, 3)
    assert np.array_equal(s.ingest_keyframe(new), new)
