"""A program crashes in the middle of its work: it comes back, nothing is lost without a word, and nobody is needed at the computer.

The other programs are killed on the long drives (``tools/fahrsimulation/reihe.json``, "absturz"), the drive driver in
``test_drivebase_sim.py``, those of the L2 in ``homemy_l2/test/test_healing.py``.

Everything is simulated: no hardware.
"""

from __future__ import annotations

import math
import time

import numpy as np

from e2e_support import WebSocketClient, crash, launched, publish_json, set_parameter
from test_drive_sim_e2e import MAP_COMMAND, MAP_STATUS, MODE_COMMAND, MODE_STATUS, START, Probe, mode_command


def test_a_crash_while_mapping_is_told_and_the_map_until_then_can_be_saved():
    """slam_toolbox came back with an empty map. The person drove on and saved one that lacked the rooms before (2026-12-26)."""

    with launched("drive_sim.launch.py", ["operator_route:=true"]) as stack:
        probe, link = Probe(stack), WebSocketClient(stack["port"])
        try:
            for command, status in ((MODE_COMMAND, MODE_STATUS), (MAP_COMMAND, MAP_STATUS)):
                link.send({"op": "advertise", "topic": command, "type": "std_msgs/String"})
                link.send({"op": "subscribe", "topic": status, "type": "std_msgs/String"})
            link.wait_status(MODE_STATUS, lambda s: s["mapping_mode"]["enable_block_reason"] is None
                             and s["mapping_mode"]["controller_connected"], 40)
            assert mode_command(link, "enable", "ios-1")["ok"]
            # Who has held the pad since before the motors got their power has to let go once (motion-gate.md, rule 6).
            set_parameter(stack, "homemy_sim_controller", "driving", False)
            probe.spin(0.5)
            set_parameter(stack, "homemy_sim_controller", "driving", True)
            probe.spin_until(lambda: probe.sim and probe.travel() > 1.5, 60, "the first metres")
            crash(stack, "async_slam_toolbox_node")
            link.drain()
            ended = link.wait_status(MODE_STATUS, lambda s: s["mapping_mode"]["state"] == "off", 15)
            assert ended["mapping_mode"]["last_end_reason"] == "map_lost"
            probe.spin(1.0)
            way, drawn = probe.travel(), probe.map
            probe.spin(4.0)
            assert probe.travel() - way < 0.005                 # the person still presses the controller, but nobody maps any more
            assert probe.map is drawn                           # and no map of the new slam_toolbox replaces the one that is left
            link.drain()
            shown = link.wait_status(MAP_STATUS, lambda s: s["ok"] and s["map"]["snapshot_available"])["map"]["summary"]
            free = np.count_nonzero(np.array(drawn.data) == 0) * drawn.info.resolution ** 2
            publish_json(link, MAP_COMMAND, {"command": "save", "name": "wohnung", "request_id": "ios-2"})
            saved = link.wait_status(MAP_STATUS, lambda s: s.get("request_id") == "ios-2")
            assert saved["ok"] and saved["storage"]["last_saved"]["fingerprint"] == shown["fingerprint"]
            probe.spin_until(lambda: probe.localization and probe.localization["mode"] == "navigation"
                             and probe.localization["ready"], 40, "localization on the saved map")
            (x, y), pose = probe.pose(), probe.localization["pose"]
            off = math.dist((x - START[0], y - START[1]), (pose["x"], pose["y"]))
            print(f"RESULT crash while mapping: {way:.1f} m driven, {free:.0f} m2 saved, "
                  f"position off by {100 * off:.0f} cm, from {probe.localization['initial_pose_source']}")
            assert free > 5.0 and off < 0.10
        finally:
            link.close()
            probe.close()


def test_after_a_crash_of_the_bridge_the_app_finds_the_robot_again():
    with launched("app_sim.launch.py", []) as stack:
        for crashes in (True, False):
            link = connect(stack["port"], within_s=20.0)
            try:
                link.send({"op": "subscribe", "topic": MODE_STATUS, "type": "std_msgs/String"})
                assert link.wait_status(MODE_STATUS)["mapping_mode"]["state"] == "off"
                if crashes:
                    crash(stack, "rosbridge_websocket")
            finally:
                link.close()


def connect(port, within_s):
    end = time.monotonic() + within_s
    while True:
        try:
            return WebSocketClient(port)
        except (OSError, AssertionError):
            assert time.monotonic() < end, "nobody answers the app any more"
            time.sleep(0.5)
