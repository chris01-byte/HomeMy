"""End-to-end test of the direction pad in the app: a phone at the real bridge drives the robot in the test stand.

``drive_sim.launch.py`` with a controller that lies on the table. The phone is a
WebSocket that sends the frames of the app 20 times a second
(contracts/hardware/manual-drive.md, contracts/api/app-bridge.md):

- without driving by hand switched on, the pad moves nothing;
- the robot moves at 0.12 m/s while somebody presses, and stands when the finger is lifted;
- when the phone falls silent while somebody presses, the robot stands within 0.5 s, and nothing moves when the phone is
  back with the finger still on the pad;
- after an emergency stop the finger has to be lifted, and the app says why the robot stands;
- the app cannot send a speed;
- in mapping mode it drives as well, without a halt while the growing map goes over the same bridge.

Everything is simulated: no hardware, no real home data.
"""

import json
import tempfile
import time

import pytest

from e2e_support import WebSocketClient, launched, publish_json, set_parameter
from test_drive_sim_e2e import MODE_COMMAND, MODE_STATUS, Probe, mode_command

PAD = "/homemy/app_pad/pressed_json"


class Phone:
    """The app with the pad open: one connection, one session."""

    def __init__(self, stack, probe, session):
        self.probe, self.session, self.began = probe, session, time.monotonic()
        self.link = WebSocketClient(stack["port"])
        self.link.send({"op": "advertise", "topic": MODE_COMMAND, "type": "std_msgs/String"})
        self.link.send({"op": "subscribe", "topic": MODE_STATUS, "type": "std_msgs/String"})
        self.link.send({"op": "advertise", "topic": PAD, "type": "std_msgs/String"})

    def press(self, seconds, drive=0, turn=0, **more):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            publish_json(self.link, PAD, {"session": self.session, "at": round(time.monotonic() - self.began, 3),
                                          "drive": drive, "turn": turn, **more})
            self.probe.spin(0.05)

    def moved(self, seconds, **press):
        since = time.monotonic()
        self.press(seconds, **press)
        return self.probe.moved_since(since)


@pytest.fixture(scope="module")
def stack():
    with tempfile.TemporaryDirectory(prefix="homemy-e2e-pad-") as directory:
        with launched("drive_sim.launch.py", ["operator_route:=false"], ready_timeout=60.0, storage_root=directory) as running:
            yield running


def test_a_phone_drives_the_robot(stack):
    probe = Probe(stack)
    try:
        probe.spin_until(lambda: probe.sim is not None and probe.gate is not None, 30, "test stand running")
        phone = Phone(stack, probe, "ios-1")
        phone.link.wait_status(MODE_STATUS, lambda s: s["mapping_mode"]["enable_block_reason"] is None, timeout=30)
        phone.press(0.5)
        assert phone.moved(1.0, drive=1) == 0.0 and "mode_off" in probe.gate["reasons"]

        assert mode_command(phone.link, "drive", "ios-drive-1")["mapping_mode"]["state"] == "driving"
        phone.press(0.5)
        probe.spin_until(lambda: probe.drive is not None and probe.drive["motors_on_since"], 40, "the motors have their power")
        phone.press(1.0)                                        # the driver wants to hear a zero command first, as from everybody
        assert phone.moved(2.0, drive=1) > 0.10, probe.gate
        assert probe.gate["steered_by"] == "app"
        assert 0.11 <= phone.moved(1.0, drive=1) <= 0.13, "0.12 m/s, whatever the app may wish"
        phone.press(0.05)
        lifted = time.monotonic()
        phone.press(0.6)
        assert probe.moved_since(lifted) < 0.03
        assert phone.moved(0.5) < 0.002

        # Somebody presses and walks out of the network: no goodbye, just nothing more.
        phone.press(1.0, drive=1)
        lost, silent = phone, time.monotonic()
        probe.spin(0.9)
        rolled = probe.moved_since(silent)
        standing = time.monotonic()
        probe.spin(1.0)
        print(f"after the last word of the phone: {100 * rolled:.1f} cm")
        assert 0.02 < rolled < 0.07 and probe.moved_since(standing) < 0.002

        # The phone is back, and the finger has never been lifted.
        phone = Phone(stack, probe, "ios-2")
        assert phone.moved(1.5, drive=1) < 0.002
        phone.press(0.2)
        assert phone.moved(1.5, drive=1) > 0.08

        # An emergency stop: the app says why nothing moves, and pressing on is no new order.
        set_parameter(stack, "lifecycle_bridge", "estop_pressed", True)
        phone.press(0.8, drive=1)
        assert phone.moved(0.5, drive=1) < 0.002
        phone.link.wait_status(MODE_STATUS, lambda s: s["mapping_mode"]["hint"] == "Der Not-Halt ist gedrückt.", timeout=5,
                               record_as="mode_status_hint")
        set_parameter(stack, "lifecycle_bridge", "estop_pressed", False)
        assert phone.moved(1.5, drive=1) < 0.002 and probe.gate["reasons"] == ["after_estop"]
        phone.press(0.3)
        assert phone.moved(1.0, turn=1, drive=1) > 0.05

        # Whoever wants to send a speed is not heard.
        phone.press(0.8)
        assert phone.moved(1.0, drive=1, speed=1.0) < 0.002
        ended = mode_command(phone.link, "disable", "ios-drive-2")
        assert ended["ok"] and ended["mapping_mode"]["last_end_reason"] == "app_disable"
        phone.press(0.5)
        assert phone.moved(1.0, drive=1) < 0.001 and "mode_off" in probe.gate["reasons"]

        # Mapping with the phone in the hand: the growing map comes over the same bridge, and the pad must not wait for it.
        screen = WebSocketClient(stack["port"])
        screen.send({"op": "subscribe", "topic": "/map", "type": "nav_msgs/OccupancyGrid", "qos": {
            "history": "keep_last", "depth": 1, "reliability": "reliable", "durability": "transient_local"}})
        assert mode_command(phone.link, "enable", "ios-map-1")["mapping_mode"]["state"] == "active"
        phone.press(0.5)
        assert phone.moved(6.0, drive=1) > 0.65, "0.12 m/s without a halt"
        screen.wait_for(lambda frame: frame.get("topic") == "/map", timeout=20)
        assert probe.sim["collision"] is False
        screen.close()
        print(json.dumps(probe.gate))
        phone.link.close()
        lost.link.close()
    finally:
        probe.close()
