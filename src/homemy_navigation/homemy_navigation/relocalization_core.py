"""When to search the whole map for the robot, and when to believe the result.

The search itself is the matcher ported from Amadeus
(global_scan_matcher.py). This module is the bookkeeping around it, without
ROS and without threads: when a search may start, how many attempts a round
has, and the rule that two searches on different scans must agree before the
result is used.

A result is believed when two consecutive searches agree and the place stands
out. Amadeus (roboter_ws 05439c7, global_scan_localizer.py) asked for a good
fit above all, 0.85 of the scan, and for a lead of 1.15 over the next place,
HomeMy at first for 1.05. Measured, the lead tells right from wrong much better
than the fit: in 600 searches from 120 places in three homes, with nothing new,
a chair, a person, a cupboard, or three people around the robot, the best place
was wrong 100 times. It then fitted up to 0.89, but led by 1.066 at most in 99
of 100 cases and by 1.103 once; the middle lead of a right one was 1.19. 0.85
and 1.05 took 77 % of the right places and three wrong ones. The rule here
takes 83 % and no wrong one, and the others where the robot was thought to be
(calculated, 2026-12-24). So now (``SearchPlanner.believable``):

- the less of the scan fits, the more the place must lead: by 1.05 where 95 %
  fit, as in a plain rectangular kitchen, where a pose turned by 180 degrees
  explains 90 % of the scan; by 1.10 where 85 % fit, by 1.175 where 70 % fit,
  and below that never;
- or no lead at all where the robot was thought to be: if its scan fits
  nowhere in the home better than there, it stands there. A robot switched on
  35 cm behind a chair had found its place about 20 times and refused it every
  time (whole software, found by the L2 session).

A perfectly symmetric scene gives a lead of 1.00 and is refused. The values
come from the simulation and must be confirmed on a real map.

A wrong result cannot move the robot into an obstacle: the motion gate's
obstacle protection does not use the map position, and the readiness check
keeps comparing the scan with the map while the robot drives.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

from homemy_navigation.global_scan_matcher import (
    ScanCandidate,
    SearchResult,
    scan_candidates_consistent,
)

STATE_IDLE = "idle"
STATE_SEARCHING = "searching"
STATE_WAITING = "waiting"  # between attempts of a round
STATE_PAUSED = "paused"  # a round ended without a result


@dataclass(frozen=True)
class SearchConfig:
    start_after_s: float = 5.0
    minimum_scan_points: int = 200
    # Fit: the smaller of the score and the share of the scan next to walls. Lead: its score over that of the next different place.
    good_fit: float = 0.95
    minimum_fit: float = 0.70
    minimum_lead: float = 1.05
    lead_per_misfit: float = 0.5
    expected_fit: float = 0.60          # where the robot was thought to be; also what holds the trust while it drives
    expected_position_m: float = 0.30
    expected_yaw_deg: float = 15.0
    required_consistent_matches: int = 2
    consensus_position_m: float = 0.20
    consensus_yaw_deg: float = 8.0
    maximum_attempts: int = 5
    retry_interval_s: float = 2.0
    pause_after_failure_s: float = 10.0

    def __post_init__(self) -> None:
        for name in ("start_after_s", "retry_interval_s", "pause_after_failure_s"):
            value = getattr(self, name)
            if not (math.isfinite(value) and value >= 0):
                raise ValueError(f"{name} must be finite and not negative")
        for name in ("good_fit", "minimum_fit", "expected_fit"):
            if not 0 < getattr(self, name) <= 1:
                raise ValueError(f"{name} must be in (0, 1]")
        if not (self.minimum_lead > 1.0 and self.lead_per_misfit >= 0.0):
            raise ValueError("minimum_lead must be greater than 1, and lead_per_misfit not negative")
        if not (self.expected_position_m > 0 and self.expected_yaw_deg > 0):
            raise ValueError("limits around the expected pose must be positive")
        if self.minimum_scan_points < 50:
            raise ValueError("minimum_scan_points must be at least 50")
        if not 1 <= self.required_consistent_matches <= self.maximum_attempts <= 10:
            raise ValueError("expected 1 <= required_consistent_matches <= maximum_attempts <= 10")
        if not (self.consensus_position_m > 0 and self.consensus_yaw_deg > 0):
            raise ValueError("consensus limits must be positive")


class SearchPlanner:
    """Attempts, consensus, and pauses of the global search. Times are monotonic seconds."""

    def __init__(self, config: SearchConfig) -> None:
        self.config = config
        self.state = STATE_IDLE
        self.attempts = 0
        self.rounds_failed = 0
        self.matches: List[ScanCandidate] = []
        self.next_attempt_at = 0.0
        self.last_reason = "not_started"

    def reset(self) -> None:
        """Forget everything, e.g. when the position is trusted again."""

        self.state = STATE_IDLE
        self.attempts = 0
        self.rounds_failed = 0
        self.matches = []
        self.next_attempt_at = 0.0
        self.last_reason = "not_started"

    def may_start(self, now: float, not_trusted_for_s: Optional[float], standing_still: bool,
                  scan_points: int) -> bool:
        """Whether a search attempt may start now.

        ``not_trusted_for_s`` is how long the position has not been trusted
        since the last attempt to set it; None means no position is known at
        all, and the search may start at once.
        """

        if self.state == STATE_SEARCHING or now < self.next_attempt_at:
            return False
        if not standing_still:
            self.last_reason = "robot_moving"
            return False
        if scan_points < self.config.minimum_scan_points:
            self.last_reason = "too_few_scan_points"
            return False
        if not_trusted_for_s is not None and self.attempts == 0 and not_trusted_for_s < self.config.start_after_s:
            return False
        return True

    def note_started(self) -> None:
        self.state = STATE_SEARCHING
        self.attempts += 1
        self.last_reason = f"searching, attempt {self.attempts}"

    def believable(self, result: SearchResult, expected: Optional[Tuple[float, float, float]] = None) -> bool:
        """Does the best place stand out? ``expected``: where the robot was thought to be, None if that is known to be wrong."""

        c, best = self.config, result.best
        fit = min(best.score, best.endpoint_within_0_15_m_ratio)
        if fit >= c.minimum_fit and result.score_ratio >= c.minimum_lead + c.lead_per_misfit * max(0.0, c.good_fit - fit):
            return True
        return (expected is not None and fit >= c.expected_fit
                and math.hypot(best.x_m - expected[0], best.y_m - expected[1]) <= c.expected_position_m
                and abs(math.remainder(best.yaw_rad - expected[2], 2 * math.pi)) <= math.radians(c.expected_yaw_deg))

    def note_result(self, now: float, result: Optional[SearchResult], error: Optional[str] = None,
                    expected: Optional[Tuple[float, float, float]] = None) -> Optional[ScanCandidate]:
        """Record one finished attempt. Returns the pose to use, or None. ``expected``: see ``believable``."""

        config = self.config
        accepted_candidate: Optional[ScanCandidate] = None
        if result is None:
            self.matches = []
            self.last_reason = error or "search_failed"
        else:
            if not self.believable(result, expected):
                self.matches = []
                self.last_reason = (f"not_unique_or_weak: score {result.best.score:.3f}, wall share "
                                    f"{result.best.endpoint_within_0_15_m_ratio:.3f}, lead {result.score_ratio:.3f}")
            else:
                best = result.best
                if self.matches and scan_candidates_consistent(
                    self.matches[-1],
                    best,
                    maximum_position_error_m=config.consensus_position_m,
                    maximum_yaw_error_rad=math.radians(config.consensus_yaw_deg),
                ):
                    self.matches.append(best)
                else:
                    self.matches = [best]
                self.last_reason = f"match {len(self.matches)} of {config.required_consistent_matches}"
                if len(self.matches) >= config.required_consistent_matches:
                    accepted_candidate = best

        if accepted_candidate is not None:
            self.state = STATE_IDLE
            self.attempts = 0
            self.matches = []
            self.next_attempt_at = now
            self.last_reason = "found"
            return accepted_candidate
        if self.attempts >= config.maximum_attempts:
            self.state = STATE_PAUSED
            self.attempts = 0
            self.matches = []
            self.rounds_failed += 1
            self.next_attempt_at = now + config.pause_after_failure_s
        else:
            self.state = STATE_WAITING
            self.next_attempt_at = now + config.retry_interval_s
        return None
