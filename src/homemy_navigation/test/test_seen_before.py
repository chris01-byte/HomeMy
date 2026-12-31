"""What only the L2 has shown, and cannot look at again."""

import math

import numpy as np

from homemy_navigation.door_path import EYE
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


WALLS = np.array([(x, y) for x in np.arange(-2.0, 3.01, 0.05) for y in (-2.0, 2.0)] + [(x, y) for y in np.arange(-2.0, 2.01, 0.05) for x in (-2.0, 3.0)])
SOMEBODY = np.array([(0.9 + 0.22 * math.cos(a), 0.22 * math.sin(a)) for a in np.linspace(0.0, 2.0 * math.pi, 28, endpoint=False)])      # at hip height
LEGS = [(0.9, -0.09, 0.05), (0.9, 0.09, 0.05)]


def scan(robot, things, noise=0.008, seed=0):
    """What the small LiDAR shows: round things (x, y, radius) in a room of 5 x 4 m."""

    rng, found = np.random.default_rng(seed), []
    ex, ey = robot[0] + EYE * math.cos(robot[2]), robot[1] + EYE * math.sin(robot[2])
    for a in np.linspace(-math.pi, math.pi, 540, endpoint=False):
        c, s = math.cos(a), math.sin(a)
        far = min(d for d in ((3.0 - ex) / c if c > 1e-6 else math.inf, (-2.0 - ex) / c if c < -1e-6 else math.inf,
                              (2.0 - ey) / s if s > 1e-6 else math.inf, (-2.0 - ey) / s if s < -1e-6 else math.inf) if d > 0)
        for x, y, r in things:
            along, beside = (x - ex) * c + (y - ey) * s, (y - ey) * c - (x - ex) * s
            if along > 0 and abs(beside) < r:
                far = min(far, along - math.sqrt(r * r - beside * beside))
        far += rng.normal(0.0, noise)
        found.append((ex + far * c, ey + far * s))
    return np.array(found)


def somebody_stood_there():
    memory, rng = SeenBefore(), np.random.default_rng(2)
    for k in range(4):
        memory.look(float(k), (0.0, 0.0, 0.0), SOMEBODY + rng.normal(0.0, 0.004, SOMEBODY.shape), scan((0.0, 0.0, 0.0), LEGS, seed=k), WALLS)
    return memory


BESIDE = 0.35, 0.10, math.radians(110.0)                      # the robot has come nearer and looks elsewhere: there the L2 cannot look


def test_somebody_who_has_left_is_forgotten_although_the_l2_cannot_look_there():
    """Somebody had stood where HomeMY was to go, and left while it looked elsewhere. For more than two minutes it gave way to nobody and said "No room
    to turn here", 0.5 m free all round (long drive "menschen", GitHub, 2026-12-31)."""

    memory, nobody = somebody_stood_there(), np.empty((0, 2))
    memory.look(4.0, BESIDE, nobody, scan(BESIDE, LEGS), WALLS)
    assert len(memory.out_of_sight(BESIDE)) > 10                                             # it stands there, and the robot turns away
    memory.look(5.0, BESIDE, SOMEBODY, scan(BESIDE, []), WALLS)                              # it has left, but the filter of the L2 remembers it yet
    assert len(memory.out_of_sight(BESIDE)) > 10
    for k in range(6, 9):
        memory.look(float(k), BESIDE, nobody, scan(BESIDE, [], seed=k), WALLS)
    assert len(memory.out_of_sight(BESIDE)) == 0


def test_it_knows_where_somebody_stood_although_the_l2_shows_them_a_moment_longer_than_the_small_lidar():
    """In the recorded drive two points at the hip of somebody stayed, and those two alone barred its way."""

    memory = somebody_stood_there()
    for k in (4, 5):
        memory.look(float(k), (0.0, 0.0, 0.0), SOMEBODY, scan((0.0, 0.0, 0.0), [], seed=k), WALLS)
    for k in range(6, 10):
        memory.look(float(k), BESIDE, np.empty((0, 2)), scan(BESIDE, [], seed=k), WALLS)
    assert len(memory.out_of_sight(BESIDE)) == 0


def test_a_table_beside_which_a_chair_stood_stays_known():
    """The chair leaves while the L2 looks at the table and still shows it: so the chair did not carry it."""

    memory, rng, end = SeenBefore(), np.random.default_rng(1), (1.35, 0.0, 0.0)
    for k, x in enumerate(np.arange(0.0, 1.4, 0.1)):
        ahead = TABLE[:, 0] - x > 0.30
        chair = [(0.90, -0.60, 0.02)] if k < 3 else []
        memory.look(float(k), (x, 0.0, 0.0), TABLE[ahead] + rng.normal(0.0, 0.004, (int(ahead.sum()), 2)), scan((x, 0.0, 0.0), chair, seed=k), WALLS)
    before = len(memory.out_of_sight(end))
    for k in range(20, 40):
        memory.look(float(k), end, np.empty((0, 2)), scan(end, [], seed=k), WALLS)
    assert before >= 4 and len(memory.out_of_sight(end)) == before


def test_the_way_on_which_somebody_walked_off_beside_the_view_does_not_count():
    """The L2 does not look there, so its filter goes on showing for up to 60 s where somebody has been. Those points have no legs any more."""

    memory, trail = somebody_stood_there(), SOMEBODY + (0.10, 0.35)
    for k in range(5, 30):
        memory.look(float(k), BESIDE, np.vstack([SOMEBODY, trail]) if k < 12 else np.empty((0, 2)), scan(BESIDE, [], seed=k), WALLS)
    assert len(memory.out_of_sight(BESIDE)) == 0


def test_somebody_who_stands_there_or_has_only_moved_a_little_stays_known():
    for legs in (LEGS, [(x + 0.10, y - 0.08, r) for x, y, r in LEGS]):
        memory = somebody_stood_there()
        before = len(memory.out_of_sight(BESIDE))
        for k in range(5, 60):
            memory.look(float(k), BESIDE, np.empty((0, 2)), scan(BESIDE, legs, seed=k), WALLS)
        assert before > 10 and len(memory.out_of_sight(BESIDE)) == before


def test_a_table_stays_known_while_something_hides_its_legs():
    legs = [(1.02, -0.45, 0.02), (1.02, -0.78, 0.02)]
    memory, rng, end = SeenBefore(), np.random.default_rng(1), (1.35, 0.0, 0.0)
    for k, x in enumerate(np.arange(0.0, 1.4, 0.1)):
        ahead = TABLE[:, 0] - x > 0.30
        memory.look(float(k), (x, 0.0, 0.0), TABLE[ahead] + rng.normal(0.0, 0.004, (int(ahead.sum()), 2)), scan((x, 0.0, 0.0), legs, seed=k), WALLS)
    before = len(memory.out_of_sight(end))
    for k in range(20, 80):                                   # somebody stands between the small LiDAR and the legs for a minute, then not any more
        between = [(1.22, -0.30, 0.12)] if k < 50 else []
        memory.look(float(k), end, np.empty((0, 2)), scan(end, legs + between, seed=k), WALLS)
    assert before >= 4 and len(memory.out_of_sight(end)) == before


def test_what_hangs_on_a_wall_stays_known_when_a_chair_below_it_leaves():
    shelf = np.stack([np.linspace(0.6, 1.2, 14), np.full(14, -1.80)], axis=1)
    memory, there = SeenBefore(), (0.9, -1.35, math.radians(90.0))
    for k in range(4):
        robot = 0.3, -1.2, math.radians(-40.0)
        memory.look(float(k), robot, shelf, scan(robot, [(0.9, -1.55, 0.04)], seed=k), WALLS)
    before = len(memory.out_of_sight(there))
    for k in range(5, 12):
        memory.look(float(k), there, np.empty((0, 2)), scan(there, [], seed=k), WALLS)
    assert before > 5 and len(memory.out_of_sight(there)) >= before - 3                      # the chair stood nearer to a few of them than the wall
