import pytest

from homemy_l2.latch import Latch, LatchLimits


class Drive:
    """Feeds the latch at 20 Hz like the collision monitor and the filter do."""

    def __init__(self, **limits):
        self.latch, self.now = Latch(LatchLimits(**limits)), 100.0

    def run(self, seconds, request=(0.0, 0.0), command=None, clouds=True, monitor=True, blocked=False):
        out = []
        for _ in range(round(seconds / 0.05)):
            self.now += 0.05
            if clouds:
                self.latch.on_obstacles(self.now - 0.15, blocked)
            if request is not None:
                self.latch.on_request(*request, self.now)
                if monitor:
                    self.latch.on_command(*(request if command is None else command), self.now)
            out.append(self.latch.output(self.now))
        return out


@pytest.fixture
def moving():
    d = Drive()
    d.run(1.0)
    assert d.latch.release(d.now) == (True, "released")
    assert d.run(0.5, (0.2, 0.1))[-1] == (0.2, 0.1)
    return d


def test_closed_at_the_start_and_only_opened_on_request():
    d = Drive()
    assert set(d.run(3.0, (0.2, 0.0))) == {(0.0, 0.0)}
    assert d.latch.closed
    ok, why = d.latch.release(d.now)
    assert not ok and "still active" in why
    d.run(1.0)
    assert d.latch.release(d.now)[0]
    assert d.run(0.2, (0.2, 0.0))[-1] == (0.2, 0.0)


def test_a_stop_stays_after_the_way_is_clear_again(moving):
    moving.latch.on_stop("stop_zone")
    assert set(moving.run(5.0, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.latch.reason == "stopped: stop_zone"
    moving.run(1.0)
    assert moving.latch.closed


def test_a_stop_that_was_not_reported_is_noticed(moving):
    out = moving.run(0.5, (0.2, 0.0), command=(0.0, 0.0))
    assert out[0] == (0.0, 0.0) and moving.latch.closed
    assert set(moving.run(1.0, (0.2, 0.0))) == {(0.0, 0.0)}


def test_lost_clouds_close_the_latch(moving):
    out = moving.run(1.0, (0.2, 0.0), clouds=False)
    assert out[2] == (0.2, 0.0) and out[-1] == (0.0, 0.0)
    assert moving.latch.reason == "no present obstacle cloud"
    assert set(moving.run(1.0, (0.2, 0.0))) == {(0.0, 0.0)}


def test_silent_monitor_closes_the_latch(moving):
    out = moving.run(1.0, (0.2, 0.0), monitor=False)
    assert out[-1] == (0.0, 0.0) and moving.latch.reason == "collision monitor is silent"


def test_normal_end_of_a_drive_keeps_the_latch_open(moving):
    moving.run(1.0)
    assert moving.run(2.0, None)[-1] == (0.0, 0.0)
    assert not moving.latch.closed
    assert moving.run(0.2, (0.1, 0.0))[-1] == (0.1, 0.0)


def test_no_release_with_an_obstacle_in_front_or_without_clouds(moving):
    moving.latch.on_stop("stop_zone")
    moving.run(1.0, blocked=True)
    assert "right in front" in moving.latch.release(moving.now)[1]
    moving.run(1.0, clouds=False)
    assert "obstacle cloud" in moving.latch.release(moving.now)[1]
    moving.run(1.0)
    assert moving.latch.release(moving.now)[0]


def test_reverse_only_where_allowed(moving):
    assert moving.run(0.2, (-0.1, 0.0))[-1] == (0.0, 0.0)
    assert not moving.latch.closed
    d = Drive(allow_reverse=True)
    d.run(1.0)
    d.latch.release(d.now)
    assert d.run(0.2, (-0.1, 0.0))[-1] == (-0.1, 0.0)
