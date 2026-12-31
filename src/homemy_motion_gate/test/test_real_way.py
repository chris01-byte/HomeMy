import math

import pytest

from homemy_motion_gate.real_way import RealWay, onward, seen_from

START = 1.0, 2.0, 0.4


def ahead(pose, metres, turned=0.0):
    return onward(pose, (metres, 0.0, turned))


def test_one_way_and_back():
    a, b = (1.0, -2.0, 3.0), (0.5, 0.7, -2.5)
    assert onward(a, seen_from(a, b)) == pytest.approx(b) and seen_from(a, onward(a, b)) == pytest.approx(b)


def test_nobody_tells_it_and_the_wheels_count_alone():
    way = RealWay()
    assert way.really(START) == pytest.approx(START) and not way.fresh(0.0)


def test_what_the_wheels_have_slipped_does_not_count():
    """12 cm by the wheels at a threshold, 4 cm in the room, and it was turned by 6 degrees that they did not notice."""

    way, really = RealWay(), ahead(START, 0.04, math.radians(6.0))
    way.told(10.0, START, START)
    way.told(12.0, really, ahead(START, 0.12))
    assert way.fresh(14.9) and not way.fresh(15.1)
    assert way.really(ahead(START, 0.12)) == pytest.approx(really)
    assert way.really(ahead(START, 0.62)) == pytest.approx(ahead(really, 0.50))         # and it goes on from there, also if nobody tells it any more


def test_whoever_notices_it_puts_it_right():
    way = RealWay()
    way.put_right(ahead(START, 0.04), ahead(START, 0.12))
    way.put_right(ahead(START, 0.05), ahead(START, 0.20))                                # it slips on: always where it is now, nothing adds up
    assert way.really(ahead(START, 0.20)) == pytest.approx(ahead(START, 0.05))


def test_it_does_not_leap_when_the_program_that_tells_it_begins_anew():
    """Its first word is that nothing has slipped so far."""

    way, wheels = RealWay(), ahead(START, 0.12)
    way.told(10.0, START, wheels)
    for now, further in ((11.0, 0.12), (12.0, 0.30)):
        wheels = ahead(START, further)
        way.told(now, wheels, wheels)
        assert way.really(wheels) == pytest.approx(ahead(START, further - 0.12))
    way.told(13.0, ahead(START, 0.30), ahead(START, 0.40))                               # and slips again
    assert way.really(ahead(START, 0.40)) == pytest.approx(ahead(START, 0.18))
