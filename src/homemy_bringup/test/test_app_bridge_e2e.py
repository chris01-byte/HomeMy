"""End-to-end test of the robot side of the app, over the real bridge.

Starts ``app_sim.launch.py`` as a separate process and talks to it over a
WebSocket with exactly the frames the iOS app sends (see
``ios/HomeMy/HomeMy/Services/RosbridgeProtocol.swift`` and
``MapRosbridgeProtocol.swift``). It covers contracts/api/app-bridge.md:
mapping mode, stop, the growing map, saving, rooms, the bridge allowlist,
the automatic end, and a lifecycle fault.

Everything is simulated. No hardware is used and nothing can move.
"""

from __future__ import annotations

import json
import math
import threading
import time

import pytest

from nav_msgs.msg import OccupancyGrid
from rclpy.qos import DurabilityPolicy, QoSProfile
from std_msgs.msg import String

from e2e_support import WebSocketClient, launched, publish_json, record, set_parameter

MODE_COMMAND = "/homemy/mapping_mode/command_json"
MODE_STATUS = "/homemy/mapping_mode/status_json"
MAP = "/map"
MAP_COMMAND = "/homemy/map_manager/command_json"
MAP_STATUS = "/homemy/map_manager/status_json"
ROOM_COMMAND = "/homemy/room_manager/command_json"
ROOM_STATUS = "/homemy/room_manager/status_json"
GRASP_REPORT = "/homemy/arm/grasp_json"
AUTO_END_S = 4.0
# MapRosbridgeProtocol.statusQueueLength of the app.
STATUS_QUEUE = 10
# MapRosbridgeProtocol.subscribeFrame() of the app.
MAP_SUBSCRIPTION = {
    "op": "subscribe", "id": "homemy-map", "topic": MAP, "type": "nav_msgs/OccupancyGrid",
    "throttle_rate": 1000, "queue_length": 1,
    "qos": {"history": "keep_last", "depth": 1, "reliability": "reliable", "durability": "transient_local"},
}


def app_accepts_mode_status(status: dict) -> bool:
    """Mirror of MappingModeStatus.isValid in the iOS app."""

    mode = status["mapping_mode"]
    timeout = mode["auto_end_timeout_s"]
    remaining = mode["auto_end_remaining_s"]
    return (
        status["schema_version"] == 1
        and status["event"] in {"status", "enable_result", "disable_result", "stop_result"}
        and bool(status["message"])
        and math.isfinite(status["time"])
        and mode["state"] in {"off", "active"}
        and isinstance(mode["controller_connected"], bool)
        and math.isfinite(timeout)
        and timeout > 0
        and (remaining is None or (mode["state"] == "active" and 0 <= remaining <= timeout))
    )


# --------------------------------------------------------------------- stack


@pytest.fixture(scope="module")
def stack():
    with launched("app_sim.launch.py", [f"auto_end_timeout_s:={AUTO_END_S}"]) as running:
        yield running


@pytest.fixture
def control(stack):
    client = WebSocketClient(stack["port"])
    # RosbridgeProtocol.setupFrames() of the app.
    client.send({"op": "advertise", "topic": MODE_COMMAND, "type": "std_msgs/String"})
    client.send({"op": "subscribe", "topic": MODE_STATUS, "type": "std_msgs/String"})
    yield client
    client.close()


@pytest.fixture
def map_link(stack):
    client = WebSocketClient(stack["port"])
    # MapRosbridgeProtocol.connectionSetupFrames() of the app.
    client.send({"op": "advertise", "topic": MAP_COMMAND, "type": "std_msgs/String"})
    client.send({"op": "advertise", "topic": ROOM_COMMAND, "type": "std_msgs/String"})
    client.send(MAP_SUBSCRIPTION)
    client.send({"id": "homemy-map-manager-status", "op": "subscribe", "queue_length": STATUS_QUEUE,
                 "topic": MAP_STATUS, "type": "std_msgs/String"})
    client.send({"id": "homemy-room-manager-status", "op": "subscribe", "queue_length": STATUS_QUEUE,
                 "topic": ROOM_STATUS, "type": "std_msgs/String"})
    yield client
    client.close()


def command(client: WebSocketClient, kind: str, request_id: str,
            record_as: str | None = None) -> dict:
    publish_json(client, MODE_COMMAND, {"command": kind, "request_id": request_id})
    result = client.wait_status(
        MODE_STATUS, lambda s: s["request_id"] == request_id, record_as=record_as
    )
    assert app_accepts_mode_status(result)
    return result


def is_map(message: dict) -> bool:
    return message.get("op") == "publish" and message.get("topic") == MAP


def ensure_off(client: WebSocketClient, tag: str) -> None:
    result = command(client, "stop", f"ios-stop-reset-{tag}")
    assert result["mapping_mode"]["state"] == "off"


# --------------------------------------------------------------------- tests


def test_full_mapping_and_room_flow(control, map_link):
    # 1. The robot reports: mapping mode off, controller connected, enable allowed.
    ready = control.wait_status(
        MODE_STATUS,
        lambda s: s["mapping_mode"]["controller_connected"]
        and s["mapping_mode"]["enable_block_reason"] is None,
        timeout=20,
        record_as="mode_status_ready",
    )
    assert ready["mapping_mode"]["state"] == "off"
    assert app_accepts_mode_status(ready)

    # 2. Mapping run: the map appears and grows.
    enabled = command(control, "enable", "ios-mode-1", record_as="mode_enable_result")
    assert enabled["ok"] and enabled["event"] == "enable_result"
    assert enabled["mapping_mode"]["state"] == "active"
    assert enabled["mapping_mode"]["auto_end_remaining_s"] is not None

    first = map_link.wait_for(is_map, timeout=20)["msg"]
    unknown_first = first["data"].count(-1)
    grown = map_link.wait_for(
        lambda m: is_map(m) and m["msg"]["data"].count(-1) < unknown_first, timeout=20
    )["msg"]
    assert grown["info"]["width"] == first["info"]["width"]

    # 3. End the run normally. Saving is offered only now.
    disabled = command(control, "disable", "ios-mode-2")
    assert disabled["mapping_mode"]["state"] == "off"
    assert disabled["mapping_mode"]["last_end_reason"] == "app_disable"

    # 4. Save the map as the app does; rooms become editable.
    map_link.drain()
    manager = map_link.wait_status(
        MAP_STATUS, lambda s: s["ok"] and s["map"]["snapshot_available"], timeout=15
    )
    fingerprint = manager["map"]["summary"]["fingerprint"]
    publish_json(map_link, MAP_COMMAND,
                 {"command": "save", "name": "wohnung", "request_id": "ios-map-1"})
    saved = map_link.wait_status(MAP_STATUS, lambda s: s.get("request_id") == "ios-map-1",
                                 record_as="map_manager_save_result")
    assert saved["ok"] and saved["event"] == "save_result"
    assert saved["storage"]["last_saved"]["fingerprint"] == fingerprint

    bound = map_link.wait_status(
        ROOM_STATUS,
        lambda s: (s.get("semantic_map") or {}).get("editable") is True,
        timeout=15,
        record_as="room_status_bound",
    )
    semantic = bound["semantic_map"]
    map_link.drain()
    saved_map = map_link.wait_for(is_map, timeout=15)
    record("map_saved", saved_map)
    assert semantic["map_ref"]["fingerprint"] == fingerprint
    revision = semantic["revision"]

    # 5. Draw a room with a navigation goal.
    room = {
        "id": "kueche",
        "name": "Küche",
        "color": "#31A8FF",
        "polygon": [
            {"x": -2.0, "y": -1.5},
            {"x": -0.5, "y": -1.5},
            {"x": -0.5, "y": 0.0},
            {"x": -2.0, "y": 0.0},
        ],
        "navigation_goal": {"x": -1.2, "y": -0.8, "yaw": 0.0},
    }
    publish_json(map_link, ROOM_COMMAND, {
        "command": "upsert_room",
        "request_id": "ios-room-1",
        "map_fingerprint": fingerprint,
        "base_revision": revision,
        "room": room,
    })
    created = map_link.wait_status(ROOM_STATUS, lambda s: s.get("request_id") == "ios-room-1",
                                   record_as="room_status_created")
    assert created["ok"], created["message"]
    assert created["semantic_map"]["revision"] > revision
    assert [r["id"] for r in created["semantic_map"]["rooms"]] == ["kueche"]

    # 6. A second run ends with the stop button; stop is idempotent.
    assert command(control, "enable", "ios-mode-3")["mapping_mode"]["state"] == "active"
    stopped = command(control, "stop", "ios-stop-1", record_as="mode_stop_result")
    assert stopped["ok"] and stopped["event"] == "stop_result"
    assert stopped["mapping_mode"]["state"] == "off"
    assert stopped["mapping_mode"]["last_end_reason"] == "app_stop"
    again = command(control, "stop", "ios-stop-1")
    assert again["ok"] and again["mapping_mode"]["state"] == "off"


def test_saved_map_reaches_a_device_that_was_early_and_one_that_is_late():
    """Right after a start /map has readers but no publisher, and the saved map is published only once.

    If the app leaves type and QoS to the bridge, the bridge takes them from the publishers it knows at the first
    subscription. At that moment there are none: the late device then never got a map, for as long as the early one
    stayed connected (2026-12-23).
    """

    with launched("app_backend.launch.py", []) as running:
        early = WebSocketClient(running["port"])
        early.send(MAP_SUBSCRIPTION)
        time.sleep(2.0)

        saved = OccupancyGrid()
        saved.info.width, saved.info.height, saved.info.resolution = 3, 2, 0.05
        saved.data = [-1, 0, 100, 0, 0, -1]
        publisher = running["node"].create_publisher(
            OccupancyGrid, MAP, QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        publisher.publish(saved)
        assert early.wait_for(is_map, timeout=15)["msg"]["data"] == list(saved.data)

        late = WebSocketClient(running["port"])
        late.send(MAP_SUBSCRIPTION)
        assert late.wait_for(is_map, timeout=15)["msg"]["data"] == list(saved.data)
        early.close()
        late.close()


def test_the_app_learns_why_the_arm_did_not_move_an_object(stack):
    """The arm is not bound in yet, so the test speaks for it, as ``contracts/griff.md`` of its repository says: latched, and
    the last report again every second. One app was there before the first grasp, one connects later."""

    subscription = {"op": "subscribe", "topic": GRASP_REPORT, "type": "std_msgs/String"}
    report = {"schema_version": 1, "id": "e2e-1", "ergebnis": "zu_schwer", "gegenstand": "Dose",
              "text": "„Dose“ ist zu schwer: etwa 1,2 kg. Der Arm darf höchstens 0,85 kg heben.",
              "gewicht_kg": 1.19, "gewicht_mindestens": False, "erlaubt_kg": 0.85, "zeit": time.time()}
    early = WebSocketClient(stack["port"])
    early.send(subscription)
    time.sleep(2.0)
    arm = stack["node"].create_publisher(
        String, GRASP_REPORT, QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
    over = threading.Event()

    def speak():
        while not over.wait(1.0):
            arm.publish(String(data=json.dumps(report, ensure_ascii=False)))

    speaker = threading.Thread(target=speak, daemon=True)
    speaker.start()
    late = None
    try:
        assert early.wait_status(GRASP_REPORT, timeout=15) == report
        late = WebSocketClient(stack["port"])
        late.send(subscription)
        assert late.wait_status(GRASP_REPORT, timeout=15) == report
    finally:
        over.set()
        speaker.join()
        stack["node"].destroy_publisher(arm)
        early.close()
        if late is not None:
            late.close()


def test_an_answer_arrives_even_if_the_next_message_follows_at_once(map_link):
    """The bridge kept one message for the app. When a command was answered and the next status came right behind it, the answer
    was gone, and the app waited for it until its time was up (GitHub run 51638495584, 2026-12-24)."""

    map_link.wait_status(MAP_STATUS)
    wanted = {f"burst-{i}" for i in range(6)}
    for request_id in sorted(wanted):
        publish_json(map_link, MAP_COMMAND, {"command": "status", "request_id": request_id})
    missing, end = set(wanted), time.monotonic() + 10.0
    while missing and time.monotonic() < end:
        try:
            missing.discard(map_link.wait_status(MAP_STATUS, lambda s: s.get("request_id") in missing, timeout=2.0)["request_id"])
        except AssertionError:
            break
    assert not missing


def test_bridge_refuses_topics_outside_the_app_contract(stack, control):
    node = stack["node"]
    control.send({"op": "advertise", "topic": "/cmd_vel", "type": "geometry_msgs/Twist"})
    control.send({"op": "publish", "topic": "/cmd_vel",
                  "msg": {"linear": {"x": 0.5, "y": 0.0, "z": 0.0},
                          "angular": {"x": 0.0, "y": 0.0, "z": 0.0}}})
    control.send({"op": "subscribe", "topic": "/rosout", "type": "rcl_interfaces/Log"})
    control.send({"op": "call_service", "service": "/homemy_sim_controller/set_parameters",
                  "args": {}})
    time.sleep(2.0)

    topics = dict(node.get_topic_names_and_types())
    assert "/cmd_vel" not in topics
    assert not any(
        m.get("topic") == "/rosout" and m.get("op") == "publish" for m in control.inbox
    )
    # The allowed status topic still works on the same connection.
    assert app_accepts_mode_status(control.wait_status(MODE_STATUS))


def test_mapping_mode_ends_by_itself_without_controller_input(stack, control):
    ensure_off(control, "auto")
    set_parameter(stack, "homemy_sim_controller", "driving", False)
    try:
        assert command(control, "enable", "ios-mode-auto")["mapping_mode"]["state"] == "active"
        control.drain()             # an "off" from before the start must not count as the end
        ended = control.wait_status(
            MODE_STATUS,
            lambda s: s["mapping_mode"]["state"] == "off",
            timeout=AUTO_END_S + 6,
            record_as="mode_status_inactivity_ended",
        )
        assert ended["mapping_mode"]["last_end_reason"] == "inactivity_timeout"
        assert app_accepts_mode_status(ended)
    finally:
        set_parameter(stack, "homemy_sim_controller", "driving", True)


def test_disconnected_controller_is_reported(stack, control):
    set_parameter(stack, "homemy_sim_controller", "connected", False)
    try:
        lost = control.wait_status(
            MODE_STATUS, lambda s: s["mapping_mode"]["controller_connected"] is False
        )
        assert app_accepts_mode_status(lost)
    finally:
        set_parameter(stack, "homemy_sim_controller", "connected", True)
    control.wait_status(MODE_STATUS, lambda s: s["mapping_mode"]["controller_connected"])


def test_lifecycle_fault_blocks_and_ends_mapping_mode(stack, control):
    ensure_off(control, "fault")
    assert command(control, "enable", "ios-mode-fault")["mapping_mode"]["state"] == "active"
    set_parameter(stack, "lifecycle_bridge", "state", "FAULT")
    try:
        ended = control.wait_status(
            MODE_STATUS, lambda s: s["mapping_mode"]["last_end_reason"] == "fault"
        )
        assert ended["mapping_mode"]["state"] == "off"
        refused = command(control, "enable", "ios-mode-fault-2", record_as="mode_enable_refused")
        assert refused["ok"] is False
        assert refused["mapping_mode"]["enable_block_reason"] == "fault"
    finally:
        set_parameter(stack, "lifecycle_bridge", "state", "READY")
    control.wait_status(MODE_STATUS, lambda s: s["mapping_mode"]["enable_block_reason"] is None)
