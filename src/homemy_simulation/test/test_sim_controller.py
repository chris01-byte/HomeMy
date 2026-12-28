"""The simulated controller: what the real chain does when the radio is lost, and a person who is given another way."""

import json

import pytest

rclpy = pytest.importorskip("rclpy")
from rclpy.parameter import Parameter  # noqa: E402

from homemy_simulation import sim_controller_node  # noqa: E402


@pytest.fixture
def controller(monkeypatch):
    context = rclpy.Context()
    rclpy.init(context=context, domain_id=94)
    node = sim_controller_node.SimController(context=context)
    node.clock, node.says = 100.0, []
    monkeypatch.setattr(sim_controller_node.time, "monotonic", lambda: node.clock)
    node.joy_pub.publish = lambda message: node.says.append(("joy", message.axes[7]))
    node.link_pub.publish = lambda message: node.says.append(("link", message.data))
    node.app_pub.publish = lambda message: node.says.append(("app", json.loads(message.data)))

    def one_tick(**settings):
        node.set_parameters([Parameter(name, value=value) for name, value in settings.items()])
        node.clock += 0.05
        node.says.clear()
        node._on_tick()
        return dict(node.says)

    node.one_tick = one_tick
    yield node
    node.destroy_node()
    rclpy.shutdown(context=context)


def test_out_of_range_the_driver_repeats_the_held_direction_and_the_watchdog_notices(controller):
    assert controller.one_tick() == {"joy": 1.0, "link": True}
    assert controller.one_tick(radio_lost=True) == {"joy": 1.0, "link": True}
    said = [controller.one_tick(driving=False) for _ in range(6)]       # the person lets go, and nobody hears it
    assert [s["joy"] for s in said] == [1.0] * 6 and [s["link"] for s in said] == [True] * 3 + [False] * 3
    assert controller.one_tick(radio_lost=False) == {"joy": 0.0, "link": True}


def test_after_the_supervision_timeout_linux_removes_the_controller(controller):
    controller.one_tick()
    controller.one_tick(radio_lost=True)
    controller.clock += 19.0
    assert controller.one_tick() == {"joy": 1.0, "link": False}
    controller.clock += 1.0
    assert controller.one_tick() == {}


def test_with_the_app_nobody_touches_the_controller_and_what_the_network_held_back_comes_all_at_once(controller):
    said = controller.one_tick(with_app=True)
    assert set(said) == {"app"} and (said["app"]["drive"], said["app"]["turn"]) == (1, 0)
    assert controller.one_tick(radio_lost=True) == {} and controller.one_tick(driving=False) == {}
    controller.one_tick(radio_lost=False)
    assert [press["drive"] for _, press in controller.says] == [1, 0, 0]
    assert [press["at"] for _, press in controller.says] == sorted({press["at"] for _, press in controller.says})


def test_a_person_is_given_another_way_while_it_runs(controller, tmp_path):
    """In mapping mode it drives the mapping route. Later somebody drives the robot from one room to another."""

    world = tmp_path / "home.json"
    world.write_text(json.dumps({"mapping_route": {"waypoints": [[5, 5], [6, 5]]}}))
    controller.pose, way = (0.0, 0.0, 0.0), {"waypoints": [[0, 0], [2, 0]], "person": {"line": True}}
    assert controller.one_tick(world_file=str(world), route=json.dumps(way))["joy"] == 1.0
    assert not controller.follower.done and controller.looks is not None
    controller.pose = (2.0, 0.0, 0.0)
    assert controller.one_tick()["joy"] == 0.0 and controller.follower.done
    assert controller.one_tick()["joy"] == 0.0                          # and it stays there
    assert controller.one_tick(route='{"waypoints": []}')["joy"] == 1.0     # no way at all: it holds the pad again
