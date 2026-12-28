"""What a real LiDAR measures wrong, besides its noise."""

import numpy as np
import pytest

from homemy_simulation.lidar_faults import with_faults

FAR = 25.0


def test_beside_an_edge_beams_end_in_the_air_and_nowhere_else():
    true, rng = np.r_[np.full(50, 1.0), np.full(50, 3.0)], np.random.default_rng(1)
    many = np.array([with_faults(true, FAR, rng, 0.5, 0.0) for _ in range(400)])
    odd = (np.abs(many - 1.0) > 0.01) & (np.abs(many - 3.0) > 0.01)
    assert odd[:, 48:52].mean(axis=0) == pytest.approx(0.5, abs=0.1) and not np.delete(odd, range(48, 52), axis=1).any()
    assert many[:, 48:52].min() >= 1.0 and many.max() <= 3.0


def test_so_many_beams_get_lost():
    seen = with_faults(np.full(20000, 2.0), FAR, np.random.default_rng(2), 0.5, 0.05)
    assert np.mean(seen == FAR) == pytest.approx(0.05, abs=0.01) and set(np.unique(seen)) == {2.0, FAR}


@pytest.mark.parametrize("true", [[1.0], [FAR] * 5, [1.0, FAR, FAR, 3.0], [1.0] + [FAR] * 10 + [3.0]])
def test_where_nothing_stands_behind_there_is_nothing_in_between(true):
    """And the last beam is no neighbour of the first: the packets of the STL-27L have twelve beams each."""

    assert with_faults(np.array(true), FAR, np.random.default_rng(3), 1.0, 0.0).tolist() == true


def test_without_faults_the_scan_stays_as_it_is():
    true = np.random.default_rng(4).uniform(0.5, 5.0, 100)
    assert (with_faults(true, FAR, np.random.default_rng(5), 0.0, 0.0) == true).all()
