"""What only the L2 has shown, and cannot look at again."""

import math

import numpy as np

from homemy_navigation.seen_before import KEPT, REACH, SeenBefore

TABLE = np.stack([np.full(12, 1.0), np.linspace(-0.40, -0.80, 12)], axis=1)       # the rim of a table to the right


def driven_past(memory, noise=0.004):
    rng = np.random.default_rng(1)
    for k, x in enumerate(np.arange(0.0, 1.5, 0.1)):
        ahead = TABLE[:, 0] - x > 0.30
        memory.look(float(k), (x, 0.0, 0.0), TABLE[ahead] + rng.normal(0.0, noise, (int(ahead.sum()), 2)))


def test_the_rim_of_a_table_that_it_has_passed_stays_known():
    memory = SeenBefore()
    driven_past(memory)
    known = memory.out_of_sight((1.4, 0.0, 0.0))
    away = np.hypot(*(TABLE - (1.4, 0.0)).T)
    assert len(known) >= 4 and all(np.hypot(*(known - p).T).min() < 0.03 for p in TABLE[away < REACH - 0.02])
    for k in range(20, 200, 5):                                                              # it stands there for three minutes
        memory.look(float(k), (1.4, 0.0, 0.0), np.empty((0, 2)))
    assert len(memory.out_of_sight((1.4, 0.0, 0.0))) == len(known)
    memory.look(20.0 + KEPT, (1.4, 0.0, 0.0), np.empty((0, 2)))
    assert len(memory.out_of_sight((1.4, 0.0, 0.0))) == 0


def test_what_it_cannot_touch_from_here_does_not_count():
    """The handle of a door had wandered 10 cm into it while the robot turned round, 0.75 m away, and closed it. The L2 shows it again before the robot
    gets there (home w4_4, whole software, 2026-12-29)."""

    memory = SeenBefore()
    driven_past(memory)
    assert np.hypot(*(memory.out_of_sight((1.4, 0.0, 0.0)) - (1.4, 0.0)).T).max() < REACH
    assert len(memory.out_of_sight((1.9, 0.0, 0.0))) == 0 and len(memory.out_of_sight((1.35, -0.5, 0.0))) >= 10


def test_where_the_l2_can_look_only_what_it_shows_now_counts():
    memory = SeenBefore()
    driven_past(memory)
    turned = 1.4, 0.0, math.radians(235.0)                                                   # it looks back at the place, and the table has gone
    assert len(memory.out_of_sight(turned)) < 3
    for k in range(3):
        memory.look(20.0 + k, turned, np.empty((0, 2)))
    assert len(memory.out_of_sight((1.4, 0.0, 0.0))) < 3


def test_a_point_that_only_one_cloud_showed_does_not_count():
    memory = SeenBefore()
    memory.look(0.0, (0.0, 0.0, 0.0), np.array([(0.5, 0.3), (0.6, -0.2)]))
    memory.look(1.0, (0.4, 0.0, 0.0), np.array([(0.505, 0.302)]))
    assert np.allclose(memory.out_of_sight((0.8, 0.0, 0.0)), [(0.5, 0.3)], atol=0.01)


def test_when_the_wheels_have_spun_it_stands_where_it_stood_as_seen_from_the_robot():
    memory, began = SeenBefore(), (1.4, 0.0, 0.3)
    driven_past(memory)

    def as_seen_from(x, y, yaw):
        to = memory.points - (x, y)
        return np.stack([to[:, 0] * math.cos(yaw) + to[:, 1] * math.sin(yaw), to[:, 1] * math.cos(yaw) - to[:, 0] * math.sin(yaw)], axis=1)

    before = as_seen_from(*began)
    along, aside, turned = 0.25, -0.04, 0.5
    c, s = math.cos(began[2]), math.sin(began[2])
    told = began[0] + along * c - aside * s, began[1] + along * s + aside * c, began[2] + turned
    memory.carried(along, aside, turned, told)
    assert np.allclose(as_seen_from(*told), before)
