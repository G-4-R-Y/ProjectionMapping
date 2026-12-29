import numpy as np
import pytest

from projection_mapping.frame_regression import compare_frames, frame_stats


def test_black_floor_and_highlight_are_independent():
    ref = np.array([[[0, 0, 0], [4, 0, 0], [255, 0, 0], [40, 40, 40]]], dtype=np.uint8)
    new = ref.copy()
    new[0, 0] = [5, 0, 0]
    new[0, 2] = [199, 0, 0]
    stats = compare_frames(ref, new)
    assert stats["black_leak_fraction"] == 0.5
    assert stats["lost_highlight_fraction"] == 1.0
    assert stats["mean_absolute_code_error"] == pytest.approx(61 / 12)
    assert stats["p95_pixel_max_error"] == pytest.approx(48.35)
    assert frame_stats(ref) == {"black_fraction": 0.5, "peak_code": 255.0}


def test_identical_and_missing_regions():
    frame = np.full((2, 3, 3), 42, dtype=np.uint8)
    assert compare_frames(frame, frame) == {
        "mean_absolute_code_error": 0.0, "p95_pixel_max_error": 0.0,
        "black_leak_fraction": None, "lost_highlight_fraction": None,
    }


def test_signed_delta_does_not_wrap():
    black = np.zeros((1, 1, 3), dtype=np.uint8)
    white = np.full_like(black, 255)
    assert compare_frames(black, white)["mean_absolute_code_error"] == 255
    assert compare_frames(white, black)["p95_pixel_max_error"] == 255
    assert compare_frames(white, black)["lost_highlight_fraction"] == 1


@pytest.mark.parametrize("frame", [np.zeros((0, 2, 3), dtype=np.uint8),
                                   np.zeros((2, 2, 4), dtype=np.uint8),
                                   np.zeros((2, 2, 3), dtype=np.float32)])
def test_invalid_frame(frame):
    with pytest.raises(ValueError):
        frame_stats(frame)


@pytest.mark.parametrize("black,bright", [(4, 4), (-1, 200), (4, 256), (True, 200)])
def test_invalid_thresholds(black, bright):
    frame = np.zeros((2, 2, 3), dtype=np.uint8)
    with pytest.raises(ValueError):
        compare_frames(frame, frame, black=black, bright=bright)


def test_mismatched_frames():
    with pytest.raises(ValueError):
        compare_frames(np.zeros((2, 2, 3), dtype=np.uint8),
                       np.zeros((2, 3, 3), dtype=np.uint8))
