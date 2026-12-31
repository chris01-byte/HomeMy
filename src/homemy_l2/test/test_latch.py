import math

import numpy as np
import pytest

from homemy_l2.latch import Latch, LatchLimits


class Drive:
    """Feeds the latch at 20 Hz like the collision monitor and the filter do."""

    def __init__(self, **limits):
        self.latch, self.now, self.arms = Latch(LatchLimits(**limits)), 100.0, (0.8, 1.0, 1.0)
        self.back = math.nan                                # nobody sees the rear
        self.may_vanish = None                              # as if only the L2 saw what is near
        self.points = None                                  # what is near

    def run(self, seconds, request=(0.0, 0.0), command=None, clouds=True, monitor=True, blocked=False, little_room=False):
        out = []
        for _ in range(round(seconds / 0.05)):
            self.latch.on_arms(self.now - 0.1, *self.arms, back=self.back, may_vanish=self.may_vanish)
            self.now += 0.05
            if clouds:
                self.latch.on_obstacles(self.now - 0.15, blocked, blocked or little_room, points=self.points)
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


HELD = dict(request=(0.2, 0.0), command=(0.0, 0.0))


def test_after_a_stop_the_robot_continues_once_the_way_was_clear_long_enough(moving):
    moving.latch.on_stop("stop_zone")
    assert set(moving.run(10.0, **HELD)) == {(0.0, 0.0)}
    assert moving.latch.reason == "stopped: stop_zone"
    assert set(moving.run(2.4, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.3, (0.2, 0.0))[-1] == (0.2, 0.0)


def test_every_interruption_starts_the_waiting_again(moving):
    for seconds, interruption in ((0.3, HELD), (0.05, dict(request=(0.2, 0.0), blocked=True)), (1.3, dict(request=(0.0, 0.0)))):
        moving.latch.on_stop("stop_zone")
        moving.run(2.0, (0.2, 0.0))
        moving.run(seconds, **interruption)
        assert set(moving.run(2.0, (0.2, 0.0))) == {(0.0, 0.0)}
    moving.latch.on_stop("stop_zone")
    moving.run(2.0, (0.2, 0.0))
    moving.latch.on_stop("stop_zone")                       # the monitor reports each of its stops, however short
    assert set(moving.run(2.0, (0.2, 0.0))) == {(0.0, 0.0)}


def test_a_pause_of_the_planner_only_stops_the_clock(moving):
    """On a busy computer a single command was zero every few seconds, and the latch never opened (simulation, 2026-12-24)."""
    moving.latch.on_stop("stop_zone")
    for _ in range(4):
        assert set(moving.run(0.6, (0.2, 0.0))) == {(0.0, 0.0)}
        moving.run(0.05, (0.0, 0.0))
    assert moving.run(0.3, (0.2, 0.0))[-1] == (0.2, 0.0)
    moving.latch.on_stop("stop_zone")
    moving.run(2.0, (0.2, 0.0))
    assert set(moving.run(0.8, (0.0, 0.0))) == {(0.0, 0.0)} and moving.latch.closed         # it does not count either


def test_goes_on_ahead_only_with_more_room_than_it_stopped_at(moving):
    """The end of a door handle lay right at the edge of the zone: 2.5 s outside, and the robot drove against it."""
    ahead, turning = (0.05, 0.0), (0.0, 0.3)
    moving.run(0.2, ahead)
    moving.latch.on_stop("stop_zone", moving.now)
    assert set(moving.run(10.0, ahead, little_room=True)) == {(0.0, 0.0)}
    assert moving.latch.doing == "waits for a clear way"
    assert moving.run(4.0, turning, little_room=True)[-1] == turning            # it may turn away
    moving.run(0.2, ahead)
    moving.latch.on_stop("stop_zone", moving.now)
    moving.run(5.0, ahead, little_room=True)
    assert moving.run(6.0, ahead)[-1] == ahead                                  # it is gone
    moving.run(1.0, ahead, clouds=False)                                        # not a stop for something ahead, such as a table
    assert moving.latch.closed and moving.run(4.0, ahead, little_room=True)[-1] == ahead


def test_a_late_command_does_not_start_the_waiting_again(moving):
    moving.latch.on_stop("stop_zone")
    for _ in range(9):
        moving.run(0.2, (0.2, 0.0))
        moving.run(0.1, None)                               # two commands of 20 a second are missing
    assert moving.run(0.3, (0.2, 0.0))[-1] == (0.2, 0.0)


def test_a_planner_that_stops_is_not_taken_for_a_stop_of_the_monitor(moving):
    moving.run(1.0, (0.2, 0.0))
    moving.run(2.0, (0.0, 0.0))
    assert not moving.latch.closed


def test_without_a_command_it_stays_closed(moving):
    moving.latch.on_stop("stop_zone")
    moving.run(20.0)
    assert moving.latch.closed


def test_only_a_person_after_the_start():
    d = Drive()
    assert set(d.run(20.0, (0.2, 0.0))) == {(0.0, 0.0)}
    assert d.latch.closed and d.latch.needs_person and d.latch.doing == "needs a person"


@pytest.mark.parametrize("fault, reason", [
    (dict(clouds=False), "no present obstacle cloud"), (dict(monitor=False), "collision monitor is silent")])
def test_heals_by_itself_after_a_fault_but_not_during_it(moving, fault, reason):
    moving.run(1.0, (0.2, 0.0), **fault)
    assert moving.latch.reason == reason and not moving.latch.needs_person
    assert set(moving.run(30.0, (0.2, 0.0), **fault)) == {(0.0, 0.0)}
    assert reason in moving.latch.doing
    assert set(moving.run(2.4, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.3, (0.2, 0.0))[-1] == (0.2, 0.0)


def test_a_fault_during_a_stop_heals_as_well(moving):
    moving.latch.on_stop("stop_zone")
    assert set(moving.run(5.0, clouds=False, **HELD)) == {(0.0, 0.0)}
    assert set(moving.run(2.3, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.4, (0.2, 0.0))[-1] == (0.2, 0.0)


def waits(drive, trouble, times=6):
    """s until the latch opens again after each of several equal troubles right after one another."""
    found = []
    for _ in range(times):
        trouble()
        assert drive.latch.closed
        start = drive.now
        while drive.latch.closed:
            drive.run(0.05, (0.2, 0.0))
        found.append(round(drive.now - start, 1))
    return found


def test_an_obstacle_that_comes_and_goes_makes_it_wait_longer_each_time(moving):
    stop = lambda: moving.latch.on_stop("stop_zone", moving.now)                # noqa: E731
    assert waits(moving, stop) == pytest.approx([2.6, 5.1, 10.1, 20.1, 30.1, 30.1], abs=0.2)
    moving.run(11.0, (0.2, 0.0))
    stop()
    assert moving.latch.patience == 2.5


@pytest.mark.parametrize("trouble", [
    lambda d: d.run(1.0, (0.2, 0.0), clouds=False), lambda d: d.run(1.0, (0.2, 0.0), monitor=False),
    lambda d: (d.latch.on_stop("invalid source", d.now), d.run(0.5, **HELD))], ids=["clouds", "monitor", "late for the monitor"])
def test_late_data_do_not_make_it_wait_longer(moving, trouble):
    """On a slow computer a cloud was late every 10 to 20 s. After a few of them the latch asked for 30 s without any
    trouble, and the robot stood in a door until the mission failed (simulation, 2026-12-24)."""
    assert waits(moving, lambda: trouble(moving)) == pytest.approx([2.6] * 6, abs=0.2)
    moving.latch.failed = 2
    trouble(moving)
    assert moving.latch.patience == 2.5
    moving.latch.on_stop("stop_zone", moving.now)               # and then there is something in the way as well
    assert moving.latch.patience == 10.0
    moving.run(10.2, (0.2, 0.0))
    moving.run(1.0, (0.2, 0.0))                                 # a success, although something late ends it
    trouble(moving)
    moving.latch.on_stop("stop_zone", moving.now)
    assert moving.latch.patience == 2.5


def test_only_a_release_without_progress_makes_it_wait_longer(moving):
    """In a narrow door it drives 5 cm/s. Three short faults 15 cm apart made it wait 3, 9 and 18 s (simulation, 2026-12-24)."""
    for speed, turning, patience in ((0.05, 0.0, 2.5), (0.0, 0.1, 2.5), (0.01, 0.0, 5.0)):
        moving.latch.failed = 0
        for _ in range(2):
            moving.latch.on_stop("stop_zone", moving.now)
            moving.run(moving.latch.patience + 0.2, (speed, turning))
            assert not moving.latch.closed
            moving.run(3.0, (speed, turning))                   # 15 cm, 17 degrees, 3 cm
        moving.latch.on_stop("stop_zone", moving.now)
        assert moving.latch.patience >= patience and (moving.latch.patience == 2.5) == (patience == 2.5)


def test_the_state_tells_a_missing_input_from_an_obstacle(moving):
    """Others read these words: a mission gave up for good while the L2 was missing for 15 s (simulation, 2026-12-24)."""
    moving.run(1.0, (0.2, 0.0), clouds=False)
    assert moving.latch.doing == "waits for: no present obstacle cloud"
    moving.run(0.5, (0.2, 0.0))
    assert moving.latch.closed and moving.latch.doing == "waits for a clear way"
    moving.run(3.0, (0.2, 0.0))
    assert not moving.latch.closed
    moving.latch.on_stop("stop_zone", moving.now)
    moving.run(0.5, **HELD)
    assert moving.latch.doing == "waits for a clear way"


def test_restart_of_the_program_is_a_fault_and_not_a_start():
    d = Drive()
    d.latch.restarted()
    assert set(d.run(2.4, (0.2, 0.0))) == {(0.0, 0.0)}
    assert d.run(0.4, (0.2, 0.0))[-1] == (0.2, 0.0)
    d = Drive(self_release_after=0.0)
    d.latch.restarted()
    assert d.latch.needs_person


def test_self_release_can_be_switched_off():
    d = Drive(self_release_after=0.0)
    d.run(1.0)
    d.latch.release(d.now)
    d.latch.on_stop("stop_zone")
    assert set(d.run(20.0, (0.2, 0.0))) == {(0.0, 0.0)}


def test_a_stop_that_was_not_reported_is_noticed(moving):
    out = moving.run(0.5, **HELD)
    assert out[0] == (0.0, 0.0) and moving.latch.closed and not moving.latch.needs_person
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


def way(outputs):
    """(m, rad) that these commands move the robot."""
    return sum(v for v, _ in outputs) * 0.05, sum(w for _, w in outputs) * 0.05


def test_reverse_only_on_the_way_it_has_just_come(moving):
    forward = way(moving.run(1.0, (0.2, 0.1)))              # 0.10 m from the fixture and 0.20 m now
    back = moving.run(20.0, (-0.1, 0.0))
    assert way(back)[0] == pytest.approx(-0.3, abs=0.02) and way(back)[1] < -0.9 * forward[1]
    assert min(back) >= (-0.1, -0.2) and back[-1] == (0.0, 0.0)
    assert not moving.latch.closed


def test_along_a_measured_way_the_command_steers_but_it_goes_no_further(moving):
    """At the edge of a carpet the wheels had spun: driving the last commands backwards turned the robot by 31 degrees."""

    def steered(seconds, command):
        out = []
        for _ in range(round(seconds / 0.05)):
            moving.latch.on_steered_back(moving.now)
            out += moving.run(0.05, command)
        return out

    moving.run(1.0, (0.2, 0.1))                             # 0.10 m from the fixture and 0.20 m now
    moving.run(2.0, (0.0, 0.2))                             # it turned on the spot, or its wheels only spun
    back = steered(3.0, (-0.05, 0.03))
    assert back[-1] == (-0.05, 0.03) and set(back) == {(0.0, 0.0), (-0.05, 0.03)}       # first it comes to rest
    back += steered(8.0, (-0.05, 0.03))
    assert way(back)[0] == pytest.approx(-0.3, abs=0.01) and back[-1] == (0.0, 0.0) and not moving.latch.closed
    assert set(moving.run(2.0, (-0.05, 0.0))) == {(0.0, 0.0)}                           # that way is used up, for its own commands as well
    moving.run(1.0, (0.2, 0.0))
    back = steered(3.0, (-0.3, 0.6))
    assert min(back) == (-0.1, 0.2) and way(back)[0] == pytest.approx(-0.2, abs=0.01)   # slowly, and only what it has just come


def test_30_cm_are_the_end_of_a_measured_way_even_with_a_view_to_the_rear(moving):
    """Owner, 2026-12-23: in a door and at the edge of a carpet 30 cm at most. Away from a table 60 cm are allowed."""
    moving.back = 0.8
    moving.run(6.0, (0.2, 0.0))
    out = []
    for _ in range(100):                                    # 0.2 m, then door_path falls silent
        moving.latch.on_steered_back(moving.now)
        out += moving.run(0.05, (-0.05, 0.0))
    out += moving.run(20.0, (-0.05, 0.0))
    assert way(out)[0] == pytest.approx(-0.3, abs=0.01)
    moving.run(0.3, (0.1, 0.0))                             # a little forward does not open the way behind those 30 cm
    assert way(moving.run(20.0, (-0.05, 0.0)))[0] == pytest.approx(-0.03, abs=0.01)
    moving.run(4.0, (0.2, 0.0))
    assert way(moving.run(20.0, (-0.05, 0.0)))[0] == pytest.approx(-0.6, abs=0.01)
    moving.run(1.0, (0.2, 0.0))                             # and after 60 cm away from a table it can leave the next door
    out = []
    for _ in range(100):
        moving.latch.on_steered_back(moving.now)
        out += moving.run(0.05, (-0.05, 0.0))
    assert way(out)[0] == pytest.approx(-0.2, abs=0.02)


class Track:
    """Where a robot goes that does what the latch tells it."""

    def __init__(self, drive):
        self.drive, self.poses = drive, [(0.0, 0.0, 0.0)]

    def go(self, seconds, command, steered=False):
        for _ in range(round(seconds / 0.05)):
            if steered:
                self.drive.latch.on_steered_back(self.drive.now)
            [(linear, turning)] = self.drive.run(0.05, command)
            x, y, yaw = self.poses[-1]
            yaw += turning * 0.05
            self.poses.append((x + linear * 0.05 * math.cos(yaw), y + linear * 0.05 * math.sin(yaw), yaw))
        return self.poses[-1]


def test_after_a_measured_way_back_its_own_way_leads_nowhere_else(moving):
    """It had turned by 14 degrees on the spot, and door_path took it back straight. That turn fell out of the way that it remembers, and on that
    way it came 3 cm beside its track. An arm touched the post of a door (home w1_4, whole software, 2026-12-30)."""
    moving.back, track = 0.8, Track(moving)
    track.go(3.0, (0.1, 0.14))
    track.go(1.25, (0.0, -0.2))
    track.go(0.75, (0.1, 0.0))
    for _ in range(2):
        track.go(2.5, (-0.05, 0.0), steered=True)
        track.go(1.0, (0.1, 0.0))
    came = list(track.poses)
    track.go(20.0, (-0.05, 0.0))
    assert math.dist(came[-1][:2], track.poses[-1][:2]) > 0.05                      # it still goes back, as far as it knows the way
    assert max(min(math.dist(p[:2], q[:2]) for q in came) for p in track.poses[len(came):]) < 0.01


def test_small_differences_of_many_ways_back_do_not_add_up(moving):
    """What it remembers of its way is 60 cm long. What it turned too far before that is not in it any more."""
    moving.back, track = 0.8, Track(moving)
    for _ in range(4):
        track.go(7.0, (0.1, 0.0))
        track.go(0.5, (0.1, 0.07))                          # 2 degrees
        track.go(2.0, (-0.05, 0.0), steered=True)
        assert moving.latch.way
    track.go(0.5, (0.1, -0.07))                             # and 2 more right away are too much
    track.go(2.0, (-0.05, 0.0), steered=True)
    track.go(0.5, (0.1, -0.07))
    track.go(2.0, (-0.05, 0.0), steered=True)
    track.go(0.5, (0.1, -0.07))
    track.go(2.0, (-0.05, 0.0), steered=True)
    assert not moving.latch.way


@pytest.mark.parametrize("own_way", [False, True])
@pytest.mark.parametrize("place, bend, goes", [
    ((-0.10, 0.335, 0.95), 0.0, False), ((-0.10, 0.335, 0.95), 2.0, True),      # the handle of a pram behind the left arm, and the way past it
    ((-0.085, 0.345, 0.95), 0.0, True), ((-0.085, 0.345, 0.95), -1.0, False),   # beside the way straight back, and the arm swings into it
    ((-0.10, 0.335, 0.20), 0.0, True), ((-0.24, 0.10, 0.20), 2.0, False)])      # so low only the base counts, and what is behind that
def test_looks_behind_itself_along_the_curve_on_which_it_goes_back(moving, place, bend, goes, own_way):
    """Until 2026-12-30 only what is straight behind it counted. bend: rad to the left on each metre back."""
    moving.back = 0.8
    moving.run(4.0, (0.05, -0.05 * bend))
    moving.points, out = np.array([place] * 2), []
    for _ in range(20):
        if not own_way:
            moving.latch.on_steered_back(moving.now)
        out += moving.run(0.05, (-0.05, 0.05 * bend))
    assert (out[-1][0] < 0.0) == goes and moving.latch.behind != goes


@pytest.mark.parametrize("sees_the_rear", [True, False])
def test_a_measured_way_back_stays_open_as_long_as_the_rear_is_seen(moving, sees_the_rear):
    """Nobody can step there unseen. Until 2026-12-30 it was closed after a minute of standing all the same, and door_path could not steer."""
    moving.back, track = 0.8 if sees_the_rear else math.nan, Track(moving)
    track.go(4.0, (0.1, 0.0))
    track.go(90.0, (0.0, 0.0))
    x, *_ = track.poses[-1]
    assert track.go(12.0, (-0.05, 0.0), steered=True)[0] == pytest.approx(x - (0.30 if sees_the_rear else 0.0), abs=0.01)


def test_further_back_than_30_cm_only_if_it_is_set_and_the_rear_is_seen():
    """For trials. The owner allows 30 cm."""
    with pytest.raises(ValueError):
        LatchLimits(steered_back=2.0)
    for back, far in ((0.8, 0.70), (math.nan, 0.30)):
        d = Drive(steered_back=0.70)
        d.back = back
        d.run(1.0)
        d.latch.release(d.now)
        track = Track(d)
        x, *_ = track.go(10.0, (0.1, 0.0))
        assert track.go(20.0, (-0.05, 0.0), steered=True)[0] == pytest.approx(x - far, abs=0.01)


@pytest.mark.parametrize("linear, turning, knows", [(0.0, 0.0, True), (0.004, 0.01, True), (0.01, 0.0, True), (0.0, 0.03, True), (-0.05, 0.0, False)])
def test_keeps_its_way_unless_somebody_else_drives_it_backwards(moving, linear, turning, knows):
    """Driving by hand does not pass the latch. Backwards the way back would then begin somewhere else."""
    moving.back = 0.8
    moving.run(2.0, (0.2, 0.0))

    def wheels(seconds, *speed):
        for _ in range(round(seconds / 0.05)):
            moving.latch.on_wheels(*speed, moving.now)
            moving.run(0.05, None)

    wheels(0.4, 0.1, 0.0)                                   # it rolls on after its last command
    for _ in range(100):                                    # an arm works, and the robot shakes
        wheels(0.05, 0.02, 0.05)
        wheels(0.05, -0.02, -0.05)
    wheels(5.0, linear, turning)
    assert (way(moving.run(5.0, (-0.05, 0.0)))[0] < -0.2) == knows


@pytest.mark.parametrize("beside, only_l2, wanted, steers", [
    ((0.8, 0.0, 1.3), (0.8, 0.0, 1.3, math.inf), 0.1, 0.035),       # the plate of a console right beside an arm
    ((0.8, 0.0, 1.3), None, 0.1, 0.035),                            # nobody knows whether the small LiDAR sees it
    ((0.8, 0.0, 1.3), (0.8, 0.0, 1.3, math.inf), 0.03, 0.03),       # in a narrow door it has to steer a little
    ((0.8, 0.0, 1.3), (0.8, 0.0, 1.3, math.inf), -0.1, -0.1),       # to the other side
    ((0.8, 0.0, 1.3), (0.8, math.radians(4), 1.3, math.inf), 0.1, 0.1),     # there is some room
    ((0.8, 0.0, 0.0), (0.8, 1.3, 1.3, math.inf), 0.1, 0.1)])        # posts: the motion gate guards them
def test_on_a_measured_way_back_no_arm_swings_against_what_only_the_l2_sees(moving, beside, only_l2, wanted, steers):
    """Straight back the arms leave behind what is beside them. Standing there would help nobody."""
    moving.back, moving.arms, moving.may_vanish = 0.8, beside, only_l2
    for _ in range(20):
        moving.latch.on_steered_back(moving.now)
        out = moving.run(0.05, (-0.05, wanted))
    assert out[-1] == (-0.05, pytest.approx(steers, abs=1e-3)) and not moving.latch.behind


@pytest.mark.parametrize("steered", [False, True])
def test_goes_back_on_a_way_on_which_somebody_has_driven_it_by_hand(steered):
    """Beside a shelf it could neither turn nor go on, and it did not know how it had come there (simulation, 2026-12-25)."""
    drive = Drive()
    drive.back = 0.8
    drive.run(1.0)
    assert drive.latch.release(drive.now)[0]
    for linear, turning in [(0.2, 0.0)] * 40 + [(0.1, 0.2)] * 40 + [(0.0, 0.3)] * 20:       # 0.6 m and 0.7 rad
        drive.latch.on_wheels(linear, turning, drive.now)
        drive.run(0.05, None)
    out = []
    for _ in range(600):
        if steered:
            drive.latch.on_steered_back(drive.now)
        out += drive.run(0.05, (-0.05, 0.0))
    assert way(out)[0] == pytest.approx(-0.3 if steered else -0.6, abs=0.04) and out[-1] == (0.0, 0.0)
    assert steered or way(out)[1] == pytest.approx(-0.7, abs=0.1) and not drive.latch.closed


@pytest.mark.parametrize("by_hand", [True, False])
@pytest.mark.parametrize("wobble, drift, goes", [(0.0, 0.005, True), (0.06, 0.0, True), (0.0, 0.02, True), (0.0, 0.25, False)])
def test_small_turns_on_its_way_need_no_room_beside_a_wall(moving, by_hand, wobble, drift, goes):
    """One degree in 40 cm held it in a corner for good: the filter knows no free angle below 4 degrees (simulation, 2026-12-25)."""
    moving.back = 0.8
    moving.latch.way.clear()
    for i in range(160):                                                # 0.4 m; at last the robot turns by 14 degrees every 5 cm
        turning = drift + (wobble if i // 8 % 2 else -wobble)
        if by_hand:
            moving.latch.on_wheels(0.05, turning, moving.now)
        moving.run(0.05, None if by_hand else (0.05, turning))
    moving.run(1.0)
    moving.arms = (0.8, 0.0, 0.0)
    gone = way(moving.run(10.0, (-0.05, 0.0)))[0]
    assert gone == pytest.approx(-0.4 if goes else 0.0, abs=0.05) and moving.latch.behind != goes


@pytest.mark.parametrize("sure", [True, False])
def test_forgets_its_way_when_it_was_moved_while_its_wheels_did_not_count(moving, sure):
    """Pushed aside with the emergency stop pressed, it went back 39 cm on a way it had never come (simulation, 2026-12-25)."""
    moving.back = 0.8
    moving.run(2.0, (0.2, 0.0))
    moving.latch.on_moved(sure)
    assert set(moving.run(5.0, (-0.05, 0.0))) == {(0.0, 0.0)}


@pytest.mark.parametrize("sure, looks", [(True, False), (False, True)])
def test_what_was_too_close_to_be_seen_may_still_be_there_if_nobody_knows_whether_it_was_moved(moving, sure, looks):
    """After a mere "unknown" of the localization it drove straight on against something that the filter hid."""
    moving.run(2.0, (0.2, 0.0))
    moving.arms = (0.03, 1.3, 1.3)
    moving.run(1.0)                                                     # the governor holds it
    moving.latch.on_moved(sure)
    moving.arms = (0.8, 1.3, 1.3)
    assert (moving.run(1.0, (0.1, 0.0))[-1] == (0.0, 0.0)) == looks and moving.latch.closed == looks


@pytest.mark.parametrize("sure", [True, False])
def test_pushing_it_free_is_the_help_it_needed(moving, sure):
    moving.run(62.0)
    moving.arms = (0.03, 1.3, 1.3)
    moving.run(5.0, (0.2, 0.0))
    assert moving.latch.needs_person and "no way back" in moving.latch.reason
    moving.latch.on_moved(sure)
    moving.arms = (0.8, 1.3, 1.3)
    assert (moving.run(3.0, (0.2, 0.0))[-1] == (0.2, 0.0)) == sure


def test_waits_on_a_measured_way_while_somebody_stands_behind_it(moving):
    def steered(seconds, back):
        moving.arms, moving.back = (0.03, 0.0, 0.0), back               # an arm beside a handle does not hold it there
        out = []
        for _ in range(round(seconds / 0.05)):
            moving.latch.on_steered_back(moving.now)
            out += moving.run(0.05, (-0.05, 0.03))
        return out

    moving.run(2.0, (0.2, 0.0))
    assert steered(2.0, 0.8)[-1] == (-0.05, 0.03)
    assert steered(2.0, 0.04)[-1] == (0.0, 0.0) and moving.latch.behind and "behind" in moving.latch.doing
    assert steered(1.0, 0.8)[-1] == (-0.05, 0.03) and not moving.latch.needs_person


def test_says_so_when_it_waits_for_somebody_behind_it_although_it_is_open(moving):
    """On its way back out of a door, for example. The mission counted an attempt for every 20 s that somebody stood there,
    and the order was over after a minute (2026-12-26). It reads the last part."""
    moving.run(2.0, (0.2, 0.0))
    for back, state in ((0.8, "open"), (0.04, "closed: something is behind it; waits for a clear way"), (0.8, "open")):
        moving.back = back
        moving.run(1.0, (-0.05, 0.0))
        assert moving.latch.state == state and not moving.latch.closed


def test_only_what_the_wheels_have_rolled_counts(moving):
    """The motion gate behind the latch was still shut, and the way back was used up before the robot moved."""

    def steered(seconds, rolls):
        for _ in range(round(seconds / 0.05)):
            moving.latch.on_steered_back(moving.now)
            moving.latch.on_wheels(rolls, 0.0, moving.now)
            out = moving.run(0.05, (-0.05, 0.0))
        return out[-1]

    moving.run(1.0, (0.2, 0.0))
    assert steered(9.0, 0.0) == (-0.05, 0.0)
    assert steered(5.8, -0.05) == (-0.05, 0.0) and steered(0.4, -0.05) == (0.0, 0.0)


def test_without_the_word_for_half_a_second_it_drives_its_commands_backwards_again(moving):
    moving.run(1.0, (0.2, 0.1))
    moving.run(0.6)
    moving.latch.on_steered_back(moving.now)
    assert moving.run(0.4, (-0.05, 0.0))[-1] == (-0.05, 0.0)
    moving.run(0.2, (-0.05, 0.0))
    linear, turning = moving.run(0.2, (-0.05, 0.0))[-1]
    assert linear == -0.05 and turning == pytest.approx(-0.025)                         # 0.5 rad/m, as it came
    moving.run(61.0)
    moving.latch.on_steered_back(moving.now)
    assert set(moving.run(0.4, (-0.05, 0.0))) == {(0.0, 0.0)}                           # somebody may stand there now


def test_no_way_back_after_a_long_stand_or_a_release(moving):
    moving.run(61.0)
    assert set(moving.run(1.0, (-0.1, 0.0))) == {(0.0, 0.0)}
    moving.run(1.0, (0.2, 0.0))
    moving.latch.on_stop("stop_zone")
    moving.run(1.0)
    assert moving.latch.release(moving.now)[0]
    assert set(moving.run(1.0, (-0.1, 0.0))) == {(0.0, 0.0)}


def test_reverse_anywhere_only_if_allowed_and_the_rear_is_seen():
    for allowed, back, moves in ((True, 0.8, True), (True, math.nan, False), (False, 0.8, False)):
        d = Drive(allow_reverse=allowed)
        d.back = back
        d.run(1.0)
        d.latch.release(d.now)
        assert (d.run(0.2, (-0.1, 0.0))[-1] == (-0.1, 0.0)) == moves


def test_turning_to_and_fro_does_not_use_up_the_way_back(moving):
    moving.run(2.0, (0.2, 0.0))
    for turning in (0.4, -0.3, 0.3, -0.4) * 3:
        moving.run(2.0, (0.0, turning))
    moving.run(1.0, (0.0, 0.2))
    out = moving.run(10.0, (-0.1, 0.0))
    assert way(out) == pytest.approx((-0.30, -0.2), abs=0.03) and max(w for _, w in out) == 0


def test_a_long_straight_drive_does_not_make_the_way_back_longer(moving):
    moving.run(20.0, (0.2, 0.0))
    assert way(moving.run(30.0, (-0.1, 0.0)))[0] == pytest.approx(-0.30, abs=0.01)


def test_with_a_view_to_the_rear_the_way_back_is_longer_and_stays_open(moving):
    moving.back = 0.8
    moving.run(20.0, (0.2, 0.0))
    moving.run(300.0)                                       # the arm works at a table
    assert way(moving.run(30.0, (-0.1, 0.0)))[0] == pytest.approx(-0.60, abs=0.01)
    moving.run(5.0, (0.2, 0.0))
    moving.back = math.nan                                  # the scanner fails: the old rule
    moving.run(70.0)
    assert set(moving.run(2.0, (-0.1, 0.0))) == {(0.0, 0.0)}


def test_does_not_go_back_into_something(moving):
    moving.run(3.0, (0.2, 0.0))
    moving.back = 0.05
    assert set(moving.run(2.0, (-0.1, 0.0))) == {(0.0, 0.0)}
    moving.back = 0.8
    assert moving.run(0.5, (-0.1, 0.0))[-1] == (-0.1, 0.0)


def test_waits_for_somebody_behind_it_and_then_looks_again(moving):
    moving.run(3.0, (0.2, 0.0))
    moving.back, moving.arms = 0.02, (0.03, 1.3, 1.3)
    assert set(moving.run(40.0, (0.2, 0.0))[1:]) == {(0.0, 0.0)}
    assert not moving.latch.needs_person and moving.latch.state.endswith("; something is behind it; waits for a clear way")
    moving.back, moving.arms = 0.8, (0.8, 1.3, 1.3)
    assert way(moving.run(3.0, (0.2, 0.0)))[0] == pytest.approx(-0.12, abs=0.01)
    assert moving.run(3.0, (0.2, 0.0))[-1] == (0.2, 0.0)


@pytest.mark.parametrize("back, step_back, steps", [(0.8, 0.12, True), (0.8, 0.0, False), (math.nan, 0.12, False)])
def test_without_a_known_way_it_steps_back_only_if_allowed_and_seen(back, step_back, steps):
    d = Drive(step_back=step_back)
    d.back = back
    d.run(1.0)
    d.latch.release(d.now)
    d.arms = (0.03, 1.3, 1.3)                               # it stands right in front of something
    d.run(0.2, (0.2, 0.0))
    d.arms = (0.8, 1.3, 1.3)
    out = d.run(6.0, (0.2, 0.0))
    if steps:
        assert min(v for v, _ in out) == -0.05 and out[-1] == (0.2, 0.0)
        assert sum(v for v, _ in out if v < 0) * 0.05 == pytest.approx(-0.12, abs=0.01)
    else:
        assert set(out) == {(0.0, 0.0)} and d.latch.needs_person


@pytest.mark.parametrize("straight_back, back, table, gone", [
    (0.45, 2.0, True, 0.45), (0.45, 0.25, True, 0.20), (0.45, math.nan, True, 0.0), (0.45, 2.0, False, 0.0), (0.0, 2.0, True, 0.0)])
def test_straight_back_from_a_table_without_a_known_way_only_if_allowed_and_seen(straight_back, back, table, gone):
    """After a restart at a table: it has come straight, for it cannot turn there. back: m that the scan of the base shows free."""
    d = Drive(straight_back=straight_back)
    d.run(0.6)
    assert d.latch.release(d.now)[0]
    out = []
    for _ in range(240):
        d.back = back + sum(v for v, _ in out) / 20
        if table:
            d.latch.on_table_ahead(d.now)
        out += d.run(0.05, (-0.05, 0.0))
    assert -sum(v for v, _ in out) / 20 == pytest.approx(gone, abs=0.02) and out[-1] == (0.0, 0.0)
    assert all(turning == 0.0 for _, turning in out)


def test_what_was_close_at_a_table_is_forgotten_after_going_back(moving):
    moving.back = 0.8
    moving.run(3.0, (0.2, 0.0))
    moving.arms = (0.8, 0.0, 0.0)                           # the hand works just above the table
    moving.run(20.0)
    moving.arms = (0.8, 1.3, 1.3)
    moving.run(5.0, (-0.1, 0.0))
    moving.run(1.0)
    assert set(moving.run(1.0, (0.0, 0.3))) == {(0.0, 0.3)} and not moving.latch.closed


def test_a_wall_beside_the_rear_does_not_matter_ahead(moving):
    """The scan shows it all the time. After a fault the robot must not think that it hides something."""
    moving.run(62.0)
    moving.arms = (0.8, 0.0, 1.3)
    moving.run(2.0, (0.2, 0.0), clouds=False)
    out = moving.run(3.5, (0.2, 0.0))
    assert out[-1] == (0.2, 0.0) and min(v for v, _ in out) == 0 and not moving.latch.needs_person


@pytest.mark.parametrize("arms, request_, stops", [
    ((0.17, 1.0, 1.0), (0.2, 0.0), False), ((0.09, 1.0, 1.0), (0.2, 0.0), True), ((0.09, 1.0, 1.0), (0.05, 0.0), False),
    ((0.8, 0.2, 1.0), (0.0, 0.5), True), ((0.8, 0.2, 1.0), (0.0, -0.5), False), ((0.8, 1.0, 0.2), (0.0, -0.5), True),
    ((0.0, 0.0, 0.0), (0.0, 0.0), False)])
def test_arm_or_object_would_touch(moving, arms, request_, stops):
    moving.arms = arms
    out = moving.run(0.3, request_)
    assert moving.latch.closed == stops and (out[-1] == ((0.0, 0.0) if stops else request_))


def test_way_in_front_of_the_arm_must_stay_clear_before_it_continues(moving):
    moving.arms = (0.05, 1.0, 1.0)
    assert set(moving.run(10.0, (0.2, 0.0))) == {(0.0, 0.0)}
    assert "arm" in moving.latch.reason and not moving.latch.needs_person
    moving.arms = (0.8, 1.0, 1.0)
    assert set(moving.run(2.4, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.3, (0.2, 0.0))[-1] == (0.2, 0.0)


def test_arms_unknown_or_absent():
    d = Drive()
    d.latch.on_arms = lambda *_, **__: None
    d.run(1.0)
    d.latch.closed = False
    d.run(0.2)
    assert d.latch.closed and "position of the arms unknown" in d.latch.doing


def test_arms_need_more_room_the_older_the_measurement(moving):
    moving.arms = (0.19, 1.3, 1.3)
    moving.run(0.2, (0.3, 0.0))
    assert moving.latch.closed                      # 0.3 m/s: 0.1 s old, 0.215 m needed
    d = moving
    d.arms = (0.8, 1.3, 1.3)
    d.run(5.5, (0.3, 0.0))
    assert not d.latch.closed
    d.latch.on_arms(d.now, 0.24, 1.3, 1.3)
    assert not d.latch._arms_stop(0.3, 0.0, d.now) and d.latch._arms_stop(0.3, 0.0, d.now + 0.2)


@pytest.mark.parametrize("long_ago", [False, True])
def test_what_is_close_beside_an_arm_neither_sends_it_back_nor_needs_a_person(moving, long_ago):
    """The filter remembers what an arm hides. In front of a wall, with raised arms and no way back, the robot asked for a person as soon as
    it turned until 4 cm were left (virtual drive, 2026-12-30). It may turn away, and only what vanishes sends it back."""
    moving.run(62.0 if long_ago else 1.0, (0.0, 0.0) if long_ago else (0.2, 0.0))
    moving.arms = (0.8, 0.0, 1.3)
    assert set(moving.run(4.0, (0.0, 0.1))[10:]) == {(0.0, 0.0)}
    assert moving.latch.doing == "waits for a clear way" and not moving.latch.needs_person
    assert moving.run(3.0, (0.0, -0.1))[-1] == (0.0, -0.1)
    if not long_ago:
        moving.run(1.0, (0.0, 0.1))
        moving.arms = (0.8, 1.3, 1.3)
        assert min(map(min, moving.run(2.0, (0.0, 0.1)))) < 0


@pytest.mark.parametrize("arms", [(0.03, 1.3, 1.3)])
def test_goes_back_to_look_again_when_something_ahead_of_an_arm_may_vanish(moving, arms):
    moving.run(1.0, (0.2, 0.0))
    moving.arms = arms
    out = moving.run(0.45, (0.2, 0.1))
    assert out[-1] == (0.0, 0.0)                    # comes to rest first, or it would leave its way
    out += moving.run(0.5, (0.2, 0.1))
    assert moving.latch.doing == "goes back to look again" and out[-1][0] == pytest.approx(-0.05)
    moving.arms = (0.8, 1.3, 1.3)                   # out of sight, not out of the way
    out += moving.run(2.2, (0.2, 0.1))
    assert way(out)[0] == pytest.approx(-0.12, abs=0.01) and out[-1] == (0.0, 0.0)
    assert moving.run(2.6, (0.2, 0.1))[-1] == (0.2, 0.1)


@pytest.mark.parametrize("seconds, looked", [(4.8, True), (1.5, False)])
def test_whoever_has_been_steered_back_out_of_a_door_has_looked_again(moving, seconds, looked):
    """24 cm back it had 18 cm around it, and asked for a person: that way was used up (homes w5_4 and w3_6, whole software, 2026-12-30)."""
    moving.back = 0.8
    moving.run(2.0, (0.15, 0.0))
    moving.arms = (0.035, 1.3, 1.3)
    moving.run(0.3)                                                     # the governor holds it, and the latch stays open
    moving.arms = (0.8, 1.3, 1.3)
    for _ in range(round(seconds / 0.05)):
        moving.latch.on_steered_back(moving.now)
        moving.run(0.05, (-0.05, 0.0))
    moving.run(1.0)
    out = moving.run(0.5, (0.1, 0.0))
    assert (out[-1] == (0.1, 0.0)) == looked and moving.latch.closed != looked and not moving.latch.needs_person


def test_after_turning_it_turns_back_to_look_again(moving):
    moving.run(62.0)
    moving.run(1.5, (0.0, 0.4))
    moving.arms = (0.8, 0.0, 1.3)
    out = moving.run(0.5, (0.0, 0.4))
    moving.arms = (0.8, 1.3, 1.3)
    linear, turning = way(out + moving.run(2.0, (0.0, 0.4)))
    assert linear == 0 and turning == pytest.approx(-0.26, abs=0.03)        # 15 degrees


def test_looks_again_only_while_somebody_asks_for_motion(moving):
    moving.latch.on_stop("creep")
    moving.latch.on_obstacles(moving.now, False, close_by=True)
    moving.latch.output(moving.now)
    assert moving.latch.hidden
    moving.run(1.0)
    assert set(moving.run(5.0)) == {(0.0, 0.0)}


def test_a_shut_gate_does_not_use_up_the_way_back(moving):
    """In a narrow door the motion gate was shut while the latch wanted to look again. It used up its way without moving and
    asked for a person (simulation, 2026-12-24)."""

    def wheels(seconds, follow):
        out = [(0.0, 0.0)]
        for _ in range(round(seconds / 0.05)):
            moving.latch.on_wheels(*(out[-1] if follow else (0.0, 0.0)), moving.now)
            out += moving.run(0.05, (0.2, 0.1))
        return out

    moving.run(1.0, (0.2, 0.0))
    moving.arms = (0.03, 1.3, 1.3)
    assert wheels(9.0, follow=False)[-1] == (-0.05, 0.0) and moving.latch.doing == "goes back to look again"
    moving.arms = (0.8, 1.3, 1.3)
    assert way(wheels(3.5, follow=True))[0] == pytest.approx(-0.12, abs=0.01) and not moving.latch.needs_person
    assert moving.run(2.6, (0.2, 0.1))[-1] == (0.2, 0.1)


def test_what_a_shut_gate_did_not_let_through_is_no_way(moving):
    """The planner wants to turn beside a post for 5 s, and the motion gate says no. Then the robot must not turn back."""
    moving.run(0.6)
    for command in ((0.0, 0.2), (0.1, 0.0)):
        for _ in range(100):
            moving.latch.on_wheels(0.0, 0.0, moving.now)
            assert moving.run(0.05, command) == [command]
        moving.run(0.6)
    for _ in range(15):                                                 # nor does every new try at the shut gate add to it
        for command, cycles in (((0.1, 0.0), 6), ((0.0, 0.0), 4)):
            for _ in range(cycles):
                moving.latch.on_wheels(0.0, 0.0, moving.now)
                moving.run(0.05, command)
    back = moving.run(20.0, (-0.05, 0.0))                               # 10 cm and 3 degrees from the fixture
    assert way(back)[0] == pytest.approx(-0.10, abs=0.01) and way(back)[1] == pytest.approx(-0.05, abs=0.01)


def test_a_measured_way_back_is_as_good_as_its_own_but_replaces_nobody_at_the_start(moving):
    def steered(drive, seconds):
        for _ in range(round(seconds / 0.05)):
            drive.latch.on_steered_back(drive.now)
            out = drive.run(0.05, (-0.05, 0.0))
        return out[-1]

    moving.run(1.0, (0.2, 0.0))
    moving.latch.way.clear()                                            # it knows none itself
    moving.arms = (0.03, 1.3, 1.3)
    moving.run(2.0, (0.2, 0.0))
    assert moving.latch.needs_person and set(moving.run(1.0, (-0.05, 0.0))) == {(0.0, 0.0)}
    assert steered(moving, 0.5) == (-0.05, 0.0) and moving.latch.needs_person
    moving.arms = (0.8, 1.3, 1.3)
    steered(moving, 1.0)                                                # 7 cm: it could look again
    assert moving.latch.closed and not moving.latch.needs_person
    assert set(moving.run(2.4, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.3, (0.2, 0.0))[-1] == (0.2, 0.0)
    started = Drive()
    started.run(1.0)
    started.latch.came = 0.3
    assert steered(started, 2.0) == (0.0, 0.0) and started.latch.needs_person


@pytest.mark.parametrize("gap", [0.05, 3.0])
def test_a_gap_of_the_scan_does_not_call_a_person_for_good(moving, gap):
    """Without a view to the rear a way older than 60 s is closed. The view was back after one scan, and nobody looked again."""
    moving.back = 0.8
    moving.run(3.0, (0.1, 0.0))
    moving.run(61.0)
    moving.arms, moving.back = (0.03, 1.3, 1.3), math.nan
    moving.run(gap, (0.1, 0.0))
    moving.arms, moving.back = (0.8, 1.3, 1.3), 0.8
    out = moving.run(6.0, (0.1, 0.0))
    assert way(out[:60])[0] == pytest.approx(-0.12, abs=0.01) and out[-1] == (0.1, 0.0) and not moving.latch.needs_person


@pytest.mark.parametrize("speed, seconds, helps", [((-0.1, 0.0), 3.0, True), ((0.0, 0.3), 2.0, True), ((0.1, 0.0), 1.0, False)])
def test_driving_it_free_by_hand_is_the_help_it_needed(moving, speed, seconds, helps):
    """Nothing but a command line could release it: somebody drove it into the open, and every order still failed."""
    moving.run(62.0)
    moving.arms = (0.03, 1.3, 1.3)
    moving.run(5.0, (0.2, 0.0))
    assert moving.latch.needs_person
    moving.arms = (0.8, 1.3, 1.3)
    for _ in range(100):                                                # an arm works, and the robot shakes: nobody drives it
        for shake in (0.02, -0.02):
            moving.latch.on_wheels(shake, 0.0, moving.now)
            moving.run(0.05, None)
    assert moving.latch.needs_person
    for _ in range(round(seconds / 0.05)):
        moving.latch.on_wheels(*speed, moving.now)
        moving.run(0.05, None)
    assert (moving.run(3.0, (0.2, 0.0))[-1] == (0.2, 0.0)) == helps


def test_a_table_ahead_is_a_way_out_even_when_it_already_needs_a_person():
    drive = Drive(straight_back=0.45)
    drive.back = 0.8
    drive.latch.restarted()
    drive.run(1.0)
    drive.arms = (0.03, 1.3, 1.3)
    drive.run(2.0, (0.05, 0.0))
    assert drive.latch.needs_person
    out = []
    for _ in range(240):
        drive.latch.on_table_ahead(drive.now)
        out += drive.run(0.05, (-0.05, 0.0))
    assert way(out)[0] == pytest.approx(-0.45, abs=0.01) and not drive.latch.needs_person


def leave_a_table(drive, seconds):
    out = []
    for _ in range(round(seconds / 0.05)):
        drive.latch.on_table_ahead(drive.now)
        out += drive.run(0.05, (-0.05, 0.0))
    return way(out)[0]


@pytest.mark.parametrize("speed", [0.12, 0.08, 0.05])
@pytest.mark.parametrize("calls", [(0.0,), (0.0, 0.01), (0.0, 0.025), (0.0, 0.015, 0.03)])
def test_goes_back_as_far_as_it_came_in_a_curve(moving, speed, calls):
    """A controller that steers changes its command every 50 ms. Back it went up to 45 cm for 36, and turned by 25 degrees
    for 20 (2026-12-26). calls: when the node asks for the output, s after each command."""
    latch, now, said = moving.latch, moving.now + 1.0, (0.0, 0.0)
    latch.way.clear()
    last = now

    def drive(seconds, command):
        nonlocal now, last, said
        total = [0.0, 0.0]
        for i in range(round(seconds / 0.05)):
            wanted = command(i)
            latch.on_arms(now - 0.1, *moving.arms, back=0.8)
            latch.on_obstacles(now - 0.1, False)
            latch.on_request(*wanted, now)
            latch.on_command(*wanted, now)
            for at in calls:
                total = [t + s * (now + at - last) for t, s in zip(total, said)]
                last, said = now + at, latch.output(now + at)
            now += 0.05
        return total

    drive(0.5, lambda i: (0.0, 0.0))
    came = drive(3.0, lambda i: (speed, 0.12 + 0.002 * (i % 7)))
    drive(1.0, lambda i: (0.0, 0.0))
    back = drive(20.0, lambda i: (-0.05, 0.0))
    assert back[0] == pytest.approx(-came[0], abs=0.006) and back[1] == pytest.approx(-came[1], abs=math.radians(0.7))
    assert not latch.way


@pytest.mark.parametrize("ahead", [(1.0, 0.0), (0.0, 1.0), (1.0, 1.5)])
def test_goes_back_at_its_own_pace_however_slowly_it_came_to_a_stand(moving, ahead):
    """The velocity smoother ends a drive with 5 mm/s, and no wheel turns that slowly. The latch gave the same speed on the way
    back and waited for the wheels: the robot stood at the kitchen counter for good (calculated approaches, 2026-12-26)."""
    drive, gone = moving, [0.0, 0.0]
    drive.latch._forget_way()

    def step(request):
        for v, w in drive.run(0.05, request):
            wheels = v if abs(v) >= 0.01 else 0.0, w if abs(w) >= 0.03 else 0.0
            gone[0], gone[1] = gone[0] + 0.05 * wheels[0], gone[1] + 0.05 * wheels[1]
            drive.latch.on_wheels(*wheels, drive.now)

    for speed in [0.05] * 60 + [0.035, 0.02, 0.005]:
        step((speed * ahead[0], speed * ahead[1]))
    there = list(gone)
    for _ in range(40):                             # it stands, the arm works
        step((0.0, 0.0))
    for _ in range(80):
        step((-0.05, 0.0))
    assert math.hypot(gone[0], gone[1]) < 0.2 * math.hypot(*there), (there, gone)


def test_what_is_left_of_the_way_from_a_table_is_no_way_elsewhere():
    """It was canceled after 20 cm. Later the robot went back 15 cm further than it had come, with nobody to see the rear."""
    drive = Drive(straight_back=0.45)
    drive.back = 0.8
    drive.latch.restarted()
    drive.run(1.0)
    assert leave_a_table(drive, 4.0) == pytest.approx(-0.2, abs=0.01)
    drive.run(1.0)
    drive.latch.on_stop("stop_zone", drive.now)
    assert drive.run(4.0, (0.05, 0.0))[-1] == (0.05, 0.0)
    came = way(drive.run(3.0, (0.05, 0.0)))[0]
    drive.back = math.nan
    assert -came - 0.09 < way(drive.run(20.0, (-0.05, 0.0)))[0] < -came


def test_at_the_next_table_it_may_go_back_again():
    """Pushed there without power it had not driven forwards since the last one, and its 45 cm were used up."""
    drive = Drive(straight_back=0.45)
    drive.back = 0.8
    drive.latch.restarted()
    drive.run(1.0)
    for _ in range(2):
        assert leave_a_table(drive, 12.0) == pytest.approx(-0.45, abs=0.01)
        drive.run(1.0)
        drive.latch.on_moved(True)


def test_a_way_driven_in_reverse_does_not_send_it_forwards():
    """allow_reverse: it had backed out, the scan failed, and "back" led it forwards again, past every check."""
    drive = Drive(allow_reverse=True)
    drive.back = 0.8
    drive.run(1.0)
    assert drive.latch.release(drive.now)[0]
    assert way(drive.run(3.0, (-0.1, 0.0)))[0] == pytest.approx(-0.3)
    drive.back = math.nan
    assert set(drive.run(3.0, (-0.1, 0.0))) == {(0.0, 0.0)}


def test_after_a_day_of_useless_releases_it_still_waits_half_a_minute(moving):
    moving.latch.failed = 5000                                          # 2 to that power is no float any more
    assert moving.latch.patience == 30.0


@pytest.mark.parametrize("steers", [True, False])
@pytest.mark.parametrize("beside", [0, 5, 15])
@pytest.mark.parametrize("turning", [0.03, -0.2])
def test_gets_out_backwards_beside_a_wall_even_if_the_command_turns(moving, steers, beside, turning):
    """Between its arms and a wall there was no room to turn. A command to go back that also turned a little closed the latch,
    and it asked for a person (2026-12-26). It goes back on its own way, or on the one that door_path has measured."""
    moving.latch.way.clear()
    moving.back = 0.8
    came = way(moving.run(2.0, (0.1, 0.0)))[0]
    moving.run(1.0)
    moving.arms, out = (0.8, math.radians(beside), math.radians(beside)), []
    for _ in range(200):
        if steers:
            moving.latch.on_steered_back(moving.now)
        out += moving.run(0.05, (-0.05, turning))
        assert not moving.latch.closed
    assert way(out)[0] == pytest.approx(-0.3 if steers else -came, abs=0.01)


def test_does_not_go_back_while_it_is_blind(moving):
    moving.run(1.0, (0.2, 0.0))
    moving.arms = (0.03, 1.3, 1.3)
    moving.run(0.2, (0.2, 0.0))
    assert set(moving.run(2.0, (0.2, 0.0), clouds=False)[12:]) == {(0.0, 0.0)}


def test_without_a_way_back_a_person_has_to_look(moving):
    moving.run(62.0)
    moving.arms = (0.03, 1.3, 1.3)
    assert set(moving.run(5.0, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.latch.needs_person and "no way back" in moving.latch.reason


@pytest.mark.parametrize("rate, stops", [(0.3, False), (-0.3, False), (0.5, False), (-0.5, True)])
def test_turning_only_as_fast_as_the_way_of_the_arm_is_seen(moving, rate, stops):
    on_arms = moving.latch.on_arms
    moving.latch.on_arms = lambda at, *free, **_: on_arms(at, *free, 1.3, 0.25)     # 14 degrees to the right
    moving.arms = (0.8, 1.3, 1.3)
    moving.run(0.3, (0.0, rate))
    assert moving.latch.closed == stops and not (stops and moving.latch.needs_person)
    assert ("sees" in moving.latch.reason) == stops


def test_a_command_the_latch_refuses_does_not_prove_a_clear_way(moving):
    moving.latch.on_stop("stop_zone")
    moving.run(7.0, (-0.1, 0.0))
    assert moving.latch.closed
    assert set(moving.run(2.3, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.4, (0.2, 0.0))[-1] == (0.2, 0.0)


def test_another_direction_starts_the_waiting_again(moving):
    moving.latch.on_stop("turn")
    moving.run(2.0, (0.0, 0.3))
    assert set(moving.run(2.3, (0.2, 0.0))) == {(0.0, 0.0)}
    assert moving.run(0.4, (0.2, -0.05))[-1] == (0.2, -0.05)


def test_steering_corrections_do_not_start_the_waiting_again(moving):
    moving.latch.on_stop("stop_zone")
    for i in range(14):
        out = moving.run(0.2, (0.2, 0.05 * (-1) ** i))
    assert out[-1] == (0.2, -0.05)


def test_looks_again_when_something_vanishes_beside_a_gently_held_robot(moving):
    """The governor held the robot, so the latch never closed. The filter then hid what was too close."""
    moving.run(1.0, (0.0, 0.3))
    moving.arms = (0.8, math.radians(1.5), 1.3)
    assert set(moving.run(3.0)) == {(0.0, 0.0)} and not moving.latch.closed
    moving.arms = (0.8, 1.3, 1.3)
    out = moving.run(2.0, (0.0, 0.3))
    assert "out of sight" in moving.latch.reason and max(w for _, w in out) <= 0 and way(out)[1] < -0.15
    assert moving.run(3.0, (0.0, 0.3))[-1] == (0.0, 0.3)


@pytest.mark.parametrize("vanished", [False, True])
def test_what_it_has_turned_away_from_is_still_there(moving, vanished):
    """It turns until 4 cm before something, away from there, and back. Then the thing is as many degrees further away, not out of sight."""
    moving.arms = (0.8, math.radians(1.5), 1.3)
    moving.run(1.0)
    for step in range(8):
        moving.arms = (0.8, math.radians(1.5 + 1.15 * step), 1.3)           # 0.2 rad/s
        moving.run(0.1, (0.0, -0.2))
    moving.arms = (0.8, 1.3 if vanished else math.radians(24), 1.3)     # it jumps where something just passes the arm
    out = moving.run(0.5, (0.0, 0.1))
    assert (out[-1] == (0.0, 0.1)) != vanished and ("out of sight" in moving.latch.reason) == vanished


def test_posts_that_come_and_go_with_the_word_of_door_path_do_not_send_it_back(moving):
    """In a door the filter leaves the posts to the motion gate while door_path says so. In every gap of that word they were
    there and then gone again, and after six gaps the robot had used up its way back (GitHub, 2026-12-26)."""
    free = moving.may_vanish = (0.8, 1.3, 1.3, math.inf)
    moving.run(3.0, (0.1, 0.0))
    for _ in range(8):
        moving.arms, moving.may_vanish = (0.02, 0.0, 0.0), (math.nan,) * 4      # and nobody knows for a moment what it is
        out = moving.run(0.2, (0.05, 0.02))
        moving.may_vanish = free
        out += moving.run(0.2, (0.05, 0.02))
        moving.arms = (0.8, 1.3, 1.3)
        out += moving.run(moving.latch.patience + 0.2, (0.05, 0.02))
        assert min(v for v, _ in out) == 0.0 and out[-1] == (0.05, 0.02) and not moving.latch.hidden
        moving.run(2.5, (0.05, 0.02))


def test_what_only_the_l2_sees_still_sends_it_back(moving):
    """The edge of a table, for example: over it the small LiDAR sees nothing. Knowing nothing for a moment changes nothing."""
    moving.run(3.0, (0.1, 0.0))
    moving.arms, moving.may_vanish = (0.03, 1.3, 1.3), (0.03, 1.3, 1.3, math.inf)
    moving.run(1.0)                                                             # the governor holds it
    moving.arms, moving.may_vanish = (0.8, 1.3, 1.3), (math.nan,) * 4
    moving.run(0.3)
    assert "ahead" in moving.latch._too_close()
    moving.may_vanish = (0.8, 1.3, 1.3, math.inf)
    assert way(moving.run(3.0, (0.1, 0.0)))[0] == pytest.approx(-0.12, abs=0.01)
    moving.may_vanish = (0.8, 1.3, 1.3, 0.03)                                   # a drawer right in front of the base
    assert moving.latch._too_close() == set()
    moving.run(0.1)
    assert moving.latch._too_close() == {"ahead"}


def test_a_door_post_beside_the_arms_does_not_send_it_back(moving):
    moving.arms = (0.8, 0.0, 0.0)
    assert set(moving.run(2.0, (0.2, 0.0))) == {(0.2, 0.0)}
    moving.arms = (0.8, 1.3, 1.3)
    assert set(moving.run(2.0, (0.2, 0.0))) == {(0.2, 0.0)}
    assert set(moving.run(1.0, (0.0, 0.3))) == {(0.0, 0.3)}         # 0.4 m further on
