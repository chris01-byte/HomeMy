"""Tests of the simulated ESS23-RS motors, including the real Modbus client."""

import os
import time

import pytest

from homemy_simulation import ess23_sim
from homemy_simulation.ess23_sim import (
    COMMAND_START,
    COMMAND_STOP,
    REG_COMMAND,
    REG_POSITION,
    REG_SETPOINT,
    REG_START_SPEED,
    Ess23Bus,
    Ess23Motor,
    PtyBusServer,
    crc16,
    with_crc,
)


def request(motor_id, function, address, value):
    return with_crc(bytes((motor_id, function, address >> 8, address & 0xFF, value >> 8, value & 0xFF)))


def test_crc_matches_the_modbus_reference_vector():
    # Read 10 registers from address 0 of device 1: CRC bytes C5 CD.
    frame = bytes((0x01, 0x03, 0x00, 0x00, 0x00, 0x0A))
    assert with_crc(frame)[-2:] == bytes((0xC5, 0xCD))
    assert crc16(with_crc(frame)) == 0


def test_setpoint_start_and_stop():
    bus = Ess23Bus([Ess23Motor(1), Ess23Motor(2)])
    motor = bus.motors[1]
    assert bus.feed(request(1, 0x06, REG_SETPOINT, (-120) & 0xFFFF)) == request(1, 0x06, REG_SETPOINT, (-120) & 0xFFFF)
    assert motor.setpoint_rpm == -120
    assert motor.target_rpm() == 0.0  # no start impulse yet
    bus.feed(request(1, 0x06, REG_COMMAND, COMMAND_START))
    assert motor.target_rpm() == -120.0
    bus.feed(request(1, 0x06, REG_SETPOINT, 60))
    assert motor.target_rpm() == 60.0  # a running motor follows a new setpoint
    bus.feed(request(1, 0x06, REG_COMMAND, COMMAND_STOP))
    assert motor.target_rpm() == 0.0
    assert bus.motors[2].target_rpm() == 0.0


def test_without_power_the_motors_forget_what_was_written_and_count_from_zero():
    motor = Ess23Motor(1)
    bus, start_speed = Ess23Bus([motor]), request(1, 0x03, REG_START_SPEED, 1)

    def turned_so_far(counts):          # as the test stand does it: the wheel turns, the motor counts
        motor.position_counts = counts + motor.offset_counts

    assert bus.feed(start_speed)[3:5] == bytes((0, 30))         # as on Amadeus after switching on
    for register, value in ((REG_START_SPEED, 5), (REG_SETPOINT, 60), (REG_COMMAND, COMMAND_START)):
        bus.feed(request(1, 0x06, register, value))
    turned_so_far(5000)
    assert bus.feed(start_speed)[3:5] == bytes((0, 5)) and motor.target_rpm() == 60.0

    bus.set_power(False)
    assert bus.feed(start_speed) == b"" and motor.target_rpm() == 0.0
    turned_so_far(5200)                 # pushed by hand meanwhile
    bus.set_power(True)
    turned_so_far(5200)
    assert bus.feed(start_speed)[3:5] == bytes((0, 30)) and motor.target_rpm() == 0.0 and motor.position_counts == 0


def test_one_motor_fails_and_the_other_goes_on():
    motors = [Ess23Motor(1, latency_s=0.0), Ess23Motor(2, latency_s=0.0)]
    bus = Ess23Bus(motors)
    setpoint, start, stop = ((REG_SETPOINT, 60), (REG_COMMAND, COMMAND_START), (REG_COMMAND, COMMAND_STOP))

    def write(motor_id, order):
        return bus.feed(request(motor_id, 0x06, *order))

    clock = [time.monotonic()]

    def speeds():                       # one second later
        clock[0] += 1.0
        return [motor.advance(clock[0]) for motor in motors]

    assert speeds() == [0.0, 0.0]
    for motor_id in (1, 2):
        write(motor_id, setpoint), write(motor_id, start)
    assert speeds() == [60.0, 60.0]

    bus.set_fault(1, "alarm")
    assert speeds() == [0.0, 60.0]
    assert write(1, setpoint) and write(1, start) and speeds() == [0.0, 60.0]       # it takes everything and stands still
    bus.set_power(False)
    bus.set_power(True)
    assert speeds() == [0.0, 0.0] and motors[0].fault == ""                         # the only way out of an alarm
    for motor_id in (1, 2):
        write(motor_id, setpoint), write(motor_id, start)
    assert speeds() == [60.0, 60.0]

    bus.set_fault(2, "cut")
    assert write(1, stop) and not write(2, stop) and speeds() == [0.0, 60.0]        # nobody can stop it but the power switch
    bus.set_power(False)
    assert speeds() == [0.0, 0.0] and motors[1].fault == "cut"
    with pytest.raises(ValueError, match="none of"):
        bus.set_fault(1, "tired")


def test_position_block_follows_the_word_order():
    high_first = Ess23Motor(1, high_word_first=True, position_counts=-2, speed_rpm=-30.0)
    low_first = Ess23Motor(2, high_word_first=False, position_counts=0x00012345, speed_rpm=30.0)
    bus = Ess23Bus([high_first, low_first])
    reply = bus.feed(request(1, 0x03, REG_POSITION, 3))
    assert reply[:3] == bytes((1, 3, 6))
    assert reply[3:9] == bytes((0xFF, 0xFF, 0xFF, 0xFE, 0xFF, 0xE2))  # -2 as uint32, -30 rpm
    reply = bus.feed(request(2, 0x03, REG_POSITION, 3))
    assert reply[3:9] == bytes((0x23, 0x45, 0x00, 0x01, 0x00, 0x1E))


def test_unknown_register_function_and_address():
    bus = Ess23Bus([Ess23Motor(1)])
    assert bus.feed(request(1, 0x03, 0x0300, 1))[:3] == bytes((1, 0x83, 0x02))
    assert bus.feed(request(1, 0x06, 0x0300, 1))[:3] == bytes((1, 0x86, 0x02))
    assert bus.feed(request(1, 0x10, 0x0000, 1))[:3] == bytes((1, 0x90, 0x01))
    assert bus.feed(request(9, 0x03, REG_POSITION, 1)) == b""  # not our device: silence


def test_garbage_and_split_frames_are_survived():
    bus = Ess23Bus([Ess23Motor(1)])
    frame = request(1, 0x03, REG_POSITION, 3)
    assert bus.feed(b"\x00\xff" + frame[:3]) == b""
    reply = bus.feed(frame[3:])
    assert reply[:2] == bytes((1, 3))
    assert bus.crc_errors >= 1


def test_real_modbus_client_over_the_pseudo_terminal(tmp_path):
    pymodbus = pytest.importorskip("pymodbus")
    from pymodbus.client import ModbusSerialClient

    motors = [Ess23Motor(1), Ess23Motor(2, position_counts=123456)]
    link = str(tmp_path / "drive")
    server = PtyBusServer(Ess23Bus(motors), link)
    client = ModbusSerialClient(port=link, baudrate=115200, bytesize=8, parity="N", stopbits=1, timeout=0.2, retries=0)
    try:
        assert os.path.islink(link)
        assert client.connect()
        keyword = "device_id" if tuple(int(p) for p in pymodbus.__version__.split(".")[:2]) >= (3, 10) else "slave"
        result = client.read_holding_registers(REG_POSITION, count=3, **{keyword: 2})
        assert not result.isError()
        assert (result.registers[0] << 16 | result.registers[1]) == 123456
        assert not client.write_register(REG_SETPOINT, 200, **{keyword: 1}).isError()
        assert not client.write_register(REG_COMMAND, COMMAND_START, **{keyword: 1}).isError()
        assert motors[0].target_rpm() == 200.0
        assert client.read_holding_registers(0x0300, count=1, **{keyword: 1}).isError()
    finally:
        client.close()
        server.close()
    assert not os.path.exists(link)


def test_a_plug_that_was_out_brings_a_new_device(tmp_path):
    """As with a real USB adapter: who held the old device open holds one that is gone."""

    bus, link = Ess23Bus([Ess23Motor(1)]), str(tmp_path / "drive")
    old = PtyBusServer(bus, link)
    held = os.open(link, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        old.close()
        assert not os.path.lexists(link)
        with pytest.raises(OSError):
            os.write(held, b"anybody there?")
        new = old.again()
        try:
            assert new.bus is bus and os.path.islink(link)
            old.close()                                     # at the end everything is closed once more, and that takes nothing away
            assert os.path.exists(link) and not new.closed
        finally:
            new.close()
    finally:
        os.close(held)


def test_the_counter_goes_on_while_the_simulation_is_busy():
    """The wheels were worked out 0.1 s late on a slow computer. The counter had stood and then leapt, and the driver ended the order because
    a motor did not follow (GitHub, 2026-12-26). A real counter waits for nobody. Both halves of the position belong to one moment."""

    bus = Ess23Bus([Ess23Motor(1)])
    motor = bus.motors[1]
    motor.position_counts, motor.counts_per_s, motor.fed_at = 0xFFFF, 2000.0, time.monotonic() - 0.1

    def position():
        reply = bus.feed(request(1, 0x03, REG_POSITION, 2))
        return int.from_bytes(reply[3:7], "big")

    first = position()
    assert 0xFFFF + 190 < first < 0xFFFF + 260
    time.sleep(0.05)
    assert first + 90 < position() < first + 200
    motor.fed_at -= 5.0                                                     # when nothing comes at all, it stands after 0.5 s
    assert position() == 0xFFFF + 1000
    motor.counts_per_s, motor.fed_at = 0.0, time.monotonic()
    assert position() == 0xFFFF


@pytest.mark.parametrize("rpm", [60, 150])
@pytest.mark.parametrize("after_s", [0.022, 0.044, 0.065])
def test_told_to_stop_it_stands_within_its_ramp_whatever_it_was_told_before(monkeypatch, rpm, after_s):
    """As the real motor on the table (2026-12-26): it stood 0.07 to 0.10 s after the stop, also right after it was told 2 rpm. The simulated
    one rolled on for 0.8 s, at the pace of that tiny speed."""

    clock = [100.0]
    monkeypatch.setattr(ess23_sim.time, "monotonic", lambda: clock[0])
    motor = Ess23Motor(1, latency_s=0.02)

    def at(when, *orders):
        clock[0] = when
        motor.advance(when)
        for address, value in orders:
            motor.write(address, value)

    at(100.0, (REG_SETPOINT, rpm), (REG_COMMAND, COMMAND_START))
    at(101.0, (REG_SETPOINT, 2))
    assert motor.turning_rpm == rpm
    told = 101.0 + after_s
    at(told, (REG_COMMAND, COMMAND_STOP))
    at(told + 0.04)
    assert motor.turning_rpm > 0.0
    at(told + 0.05, (REG_COMMAND, COMMAND_STOP))            # once more, as the driver does when it hears no answer
    at(told + 0.13)
    assert motor.turning_rpm == 0.0
    at(told + 0.5, (REG_SETPOINT, rpm), (REG_COMMAND, COMMAND_START))
    at(told + 0.7)
    assert motor.turning_rpm == rpm                         # and it starts again as ever
