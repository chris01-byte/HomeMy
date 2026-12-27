"""The parts of the radio-link watchdog that need no ROS and no hardware."""

import os
import pathlib
import threading
import time

import pytest

from homemy_manual_drive.controller_link import (
    EV_SYN,
    EVENT_SIZE,
    EventDecoder,
    GapMeter,
    InputDevice,
    LinkMonitor,
    SYN_REPORT,
    encode_event,
    list_input_devices,
    motion_sensors,
)
from homemy_manual_drive.link_check import listen, timeout_in, verdict

EV_ABS, EV_MSC, MSC_TIMESTAMP = 0x03, 0x04, 0x05


def motion_report(timestamp_us):
    """Nothing has moved: hid-playstation writes the time stamp all the same."""

    return encode_event(EV_ABS, 0x00, 12) + encode_event(EV_MSC, MSC_TIMESTAMP, timestamp_us) + encode_event(EV_SYN, SYN_REPORT, 0)


def names(*those):
    return [InputDevice(f"/dev/input/event{3 + index}", name) for index, name in enumerate(those)]


def test_lists_devices_with_names(tmp_path):
    for index, name in enumerate(("Wireless Controller", "Wireless Controller Motion Sensors", "Wireless Controller Touchpad")):
        device = tmp_path / f"event{index}" / "device"
        device.mkdir(parents=True)
        (device / "name").write_text(name + "\n")
    assert list_input_devices(str(tmp_path), "/dev/input")[1] == InputDevice("/dev/input/event1", "Wireless Controller Motion Sensors")
    assert list_input_devices(str(tmp_path / "nothing")) == []


def test_only_the_motion_sensors_count_over_bluetooth_and_over_the_cable():
    assert motion_sensors(names("Wireless Controller", "Wireless Controller Touchpad")) == []
    [found] = motion_sensors(names("Wireless Controller", "Wireless Controller Touchpad", "Wireless Controller Motion Sensors"))
    assert found.event_path == "/dev/input/event5"
    assert len(motion_sensors(names("Sony Interactive Entertainment Wireless Controller Motion Sensors"))) == 1
    assert len(motion_sensors(names(*["Wireless Controller Motion Sensors"] * 2))) == 2


def test_reports_are_counted_across_split_reads():
    decoder, data = EventDecoder(), motion_report(1000) + motion_report(5000)
    assert len(data) == 6 * EVENT_SIZE
    assert decoder.feed(data[:10]) == 0
    assert decoder.feed(data[10:3 * EVENT_SIZE]) == 1
    assert decoder.feed(data[3 * EVENT_SIZE:]) == 1
    assert decoder.feed(data[:2 * EVENT_SIZE]) == 0                     # not finished


def test_the_link_is_up_while_reports_come():
    monitor = LinkMonitor(0.15)
    assert not monitor.link_up(10.0)
    monitor.note_reports(1, 10.0)
    assert monitor.link_up(10.149) and not monitor.link_up(10.16)
    monitor.note_reports(0, 10.2)
    assert not monitor.link_up(10.2)
    assert not monitor.link_up(9.0)                                     # the clock went backwards
    monitor.note_reports(3, 10.3)
    monitor.device_lost()
    assert not monitor.link_up(10.31)


def test_after_a_gap_it_must_be_heard_for_a_while():
    """At the edge of the range single reports come through. The robot would jerk with each of them."""

    monitor = LinkMonitor(0.15, steady_s=0.1)
    for now in (0.0, 0.3, 0.6, 0.9):
        monitor.note_reports(1, now)
        assert not monitor.link_up(now)
    for step in range(1, 31):
        monitor.note_reports(1, 0.9 + 0.004 * step)
        assert monitor.link_up(0.9 + 0.004 * step) is (step > 25) or step == 25
    assert monitor.link_up(1.1) and not monitor.link_up(1.2)            # 0.15 s after the last one it is lost all the same


@pytest.mark.parametrize("settings", [(0.0, 0.0), (-1.0, 0.0), (float("nan"), 0.0), (float("inf"), 0.0), (0.15, -0.1), (0.15, float("nan"))])
def test_impossible_settings_are_refused(settings):
    with pytest.raises(ValueError):
        LinkMonitor(*settings)


def test_the_longest_silence_is_measured():
    meter = GapMeter()
    assert meter.rate_hz() == 0.0
    for now in (1.0, 1.004, 1.008, 1.050, 1.054):
        meter.note_reports(1, now)
    meter.note_reports(0, 9.0)
    assert meter.longest_s == pytest.approx(0.042) and meter.rate_hz() == pytest.approx(4 / 0.054)


@pytest.mark.parametrize("longest, says", [(0.03, "passt"), (0.09, "link_timeout_s: 0.20"), (0.4, "zu schlecht")])
def test_the_check_says_what_to_do(longest, says):
    assert says in verdict(longest, 0.15)


def test_the_check_knows_the_limit_that_counts_on_this_robot(tmp_path):
    delivered = pathlib.Path(__file__).resolve().parents[1] / "config" / "manual_drive.yaml"
    local = tmp_path / "robot_local.yaml"
    assert timeout_in(delivered, local) == 0.15                 # no local file
    local.write_text("controller_link:\n  ros__parameters:\n    note: x\n")
    assert timeout_in(delivered, local) == 0.15                 # as the template is delivered
    local.write_text("controller_link:\n  ros__parameters:\n    note: x\n    link_timeout_s: 0.25\n")
    assert timeout_in(delivered, local) == 0.25


def test_the_check_listens_to_the_device(tmp_path):
    path = tmp_path / "event7"
    os.mkfifo(path)

    def controller():
        with open(path, "wb", buffering=0) as device:
            for number in range(60):
                device.write(motion_report(4000 * number))
                time.sleep(0.12 if number == 30 else 0.005)
            time.sleep(0.5)                                             # switched off, and Linux has not noticed yet

    threading.Thread(target=controller, daemon=True).start()
    meter = listen(str(path), 0.6, say=lambda _line: None)
    assert 40 <= meter.reports <= 60 and meter.longest_s >= 0.12
