"""Tests of the search bookkeeping (no ROS)."""

import math

import pytest

from homemy_navigation.global_scan_matcher import ScanCandidate, SearchResult
from homemy_navigation.relocalization_core import (
    STATE_IDLE,
    STATE_PAUSED,
    STATE_SEARCHING,
    STATE_WAITING,
    SearchConfig,
    SearchPlanner,
)


def result(x=2.0, y=1.0, yaw=0.3, score=0.97, ratio=0.99, second=0.80):
    return SearchResult(
        candidates=(
            ScanCandidate(x, y, yaw, score, ratio),
            ScanCandidate(x + 3.0, y, yaw + 2.0, second, 0.7),
        ),
        valid_scan_points=600,
    )


def attempt(planner, now, outcome, expected=None):
    assert planner.may_start(now, None, True, 600)
    planner.note_started()
    assert planner.state == STATE_SEARCHING
    return planner.note_result(now + 2.0, outcome, expected=expected)


def test_unknown_position_starts_at_once_but_a_set_position_gets_time():
    planner = SearchPlanner(SearchConfig(start_after_s=5.0))
    assert planner.may_start(0.0, None, True, 600)
    assert not planner.may_start(0.0, 2.0, True, 600)
    assert planner.may_start(0.0, 5.5, True, 600)


def test_no_search_while_moving_or_with_a_poor_scan():
    planner = SearchPlanner(SearchConfig())
    assert not planner.may_start(0.0, None, False, 600)
    assert planner.last_reason == "robot_moving"
    assert not planner.may_start(0.0, None, True, 50)
    assert planner.last_reason == "too_few_scan_points"


def test_two_agreeing_results_are_needed():
    planner = SearchPlanner(SearchConfig())
    assert attempt(planner, 0.0, result()) is None
    assert planner.state == STATE_WAITING
    assert not planner.may_start(2.5, None, True, 600)  # retry interval
    pose = attempt(planner, 4.5, result(x=2.05, yaw=0.32))
    assert pose is not None and pose.x_m == pytest.approx(2.05)
    assert planner.state == STATE_IDLE and planner.last_reason == "found"


def test_disagreeing_results_do_not_count_together():
    planner = SearchPlanner(SearchConfig())
    assert attempt(planner, 0.0, result()) is None
    assert attempt(planner, 5.0, result(x=6.0, y=3.0, yaw=-2.0)) is None  # elsewhere
    assert attempt(planner, 10.0, result(x=6.02, y=3.0, yaw=-2.0)) is not None


def test_weak_or_ambiguous_results_are_refused():
    planner = SearchPlanner(SearchConfig())
    assert attempt(planner, 0.0, result(score=0.80)) is None
    assert "not_unique_or_weak" in planner.last_reason
    assert attempt(planner, 5.0, result(ratio=0.65)) is None
    # A mirror-symmetric room: the second hypothesis is as good as the first.
    assert attempt(planner, 10.0, result(score=0.97, second=0.96)) is None
    assert planner.matches == []


def test_a_slightly_symmetric_room_is_accepted_with_the_homemy_margin():
    # Kitchen of the test apartment: best 0.975, turned by 180 degrees 0.919.
    planner = SearchPlanner(SearchConfig())
    assert attempt(planner, 0.0, result(score=0.975, second=0.919)) is None
    assert attempt(planner, 5.0, result(score=0.975, second=0.919)) is not None
    strict = SearchPlanner(SearchConfig(minimum_lead=1.15))
    assert attempt(strict, 0.0, result(score=0.975, second=0.919)) is None
    assert strict.matches == []


@pytest.mark.parametrize("score, ratio, lead, believed", [
    (0.98, 0.99, 1.06, True),       # a plain rectangular kitchen
    (0.90, 0.84, 1.12, True),       # 84 % was refused before, whatever the lead
    (0.86, 0.86, 1.056, False),     # wrong by 5.5 m in a room that the map hardly knows; believed before
    (0.79, 0.78, 1.103, False),     # wrong by 7 m there, with a person beside the robot
    (0.79, 0.78, 1.15, True),
    (0.72, 0.65, 1.30, False),
])
def test_the_less_of_the_scan_fits_the_more_a_place_must_stand_out(score, ratio, lead, believed):
    assert SearchPlanner(SearchConfig()).believable(result(score=score, ratio=ratio, second=score / lead)) is believed


def test_where_the_robot_was_thought_to_be_it_is_enough_that_the_scan_fits_nowhere_better():
    """Switched on 35 cm behind a chair: score 0.80, share 0.78, lead 1.09, and refused about 20 times (2026-12-24)."""

    planner = SearchPlanner(SearchConfig())
    chair = result(score=0.80, ratio=0.78, second=0.80 / 1.09)
    assert not planner.believable(chair) and planner.believable(chair, (2.02, 1.02, 0.3))
    place = result(score=0.75, ratio=0.70, second=0.749)
    assert not planner.believable(place)
    assert planner.believable(place, (2.2, 1.1, 0.3 + math.radians(10.0)))
    for elsewhere in ((2.4, 1.0, 0.3), (2.0, 1.0, 0.3 + math.radians(20.0)), (2.0, 1.0, 0.3 - math.pi)):
        assert not planner.believable(place, elsewhere)
    assert not planner.believable(result(score=0.75, ratio=0.55, second=0.7), (2.0, 1.0, 0.3))
    assert attempt(planner, 0.0, place, (2.0, 1.0, 0.3)) is None
    assert attempt(planner, 5.0, place, (2.0, 1.0, 0.3)) is not None


def test_a_failed_search_breaks_the_consensus():
    planner = SearchPlanner(SearchConfig())
    assert attempt(planner, 0.0, result()) is None
    assert attempt(planner, 5.0, None) is None
    assert attempt(planner, 10.0, result()) is None  # counts as the first match again
    assert attempt(planner, 15.0, result()) is not None


def test_a_round_without_result_pauses_and_then_tries_again():
    planner = SearchPlanner(SearchConfig(maximum_attempts=3, pause_after_failure_s=10.0))
    now = 0.0
    for _ in range(3):
        assert attempt(planner, now, result(score=0.5)) is None
        now += 5.0
    assert planner.state == STATE_PAUSED and planner.rounds_failed == 1
    finished = now - 5.0 + 2.0
    assert not planner.may_start(finished + 9.0, None, True, 600)
    assert planner.may_start(finished + 10.5, None, True, 600)  # heals by itself: never latched


def test_reset_forgets_everything():
    planner = SearchPlanner(SearchConfig())
    attempt(planner, 0.0, result())
    planner.reset()
    assert planner.state == STATE_IDLE and planner.matches == [] and planner.attempts == 0


@pytest.mark.parametrize(
    "kwargs",
    [dict(minimum_lead=1.0), dict(lead_per_misfit=-0.1), dict(minimum_fit=0.0), dict(expected_yaw_deg=0.0),
     dict(maximum_attempts=1, required_consistent_matches=2),
     dict(minimum_scan_points=10), dict(start_after_s=math.nan), dict(consensus_position_m=0.0)],
)
def test_invalid_configuration_is_refused(kwargs):
    with pytest.raises(ValueError):
        SearchConfig(**kwargs)
