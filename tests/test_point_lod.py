import numpy as np
import pytest

from projection_mapping.point_lod import spatial_point_indices


def test_spatial_coverage_beats_stride_on_ordered_cloud():
    # Every even point is in one voxel; stride-two misses the other cluster.
    points = np.tile([[0., 0., 0.], [10., 0., 0.]], (8, 1))
    assert spatial_point_indices(points, 2).tolist() == [0, 1]
    assert len(np.unique(points[::8], axis=0)) == 1


def test_nested_budget_and_determinism():
    points = np.random.default_rng(5).uniform(-1, 1, (1000, 3))
    before = points.copy()
    previous = set()
    for budget in (1, 8, 30, 64, 200, 1000):
        indices = spatial_point_indices(points, budget)
        assert 1 <= len(indices) <= budget
        assert previous <= set(indices)
        assert np.array_equal(indices, np.unique(indices))
        assert np.array_equal(indices, spatial_point_indices(points, budget))
        previous = set(indices)
    assert np.array_equal(points, before)


def test_degenerate_empty_and_small_cloud():
    assert spatial_point_indices(np.empty((0, 3)), 1).size == 0
    assert spatial_point_indices(np.zeros((20, 3)), 2).tolist() == [0]
    assert spatial_point_indices(np.zeros((2, 3)), 2).tolist() == [0, 1]


def test_extreme_finite_positions_and_grid_boundary():
    limit = np.finfo(np.float64).max
    points = np.array([[-limit, 0, 0], [limit, 0, 0], [0, 0, 0]])
    with np.errstate(over="raise", invalid="raise"):
        assert spatial_point_indices(points, 2, max_depth=1).tolist() == [0, 1]


@pytest.mark.parametrize("points", [np.zeros((3, 2)), np.array([[np.nan, 0, 0]]),
                                    np.array([[np.inf, 0, 0]]), np.array([[1j, 0, 0]])])
def test_invalid_points(points):
    with pytest.raises(ValueError):
        spatial_point_indices(points, 1)


@pytest.mark.parametrize("budget,depth", [(0, 8), (True, 8), (1.5, 8), (2, -1), (2, 11)])
def test_invalid_parameters(budget, depth):
    with pytest.raises(ValueError):
        spatial_point_indices(np.zeros((3, 3)), budget, max_depth=depth)


def test_input_cap():
    with pytest.raises(ValueError, match="offline baseline limit"):
        spatial_point_indices(np.broadcast_to(0., (1_000_001, 3)), 100)
