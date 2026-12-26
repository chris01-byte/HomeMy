# Ported from Roboter_ws 08a4b9a, src/robot_state_estimation/test/. Changed for HomeMy:
# device names, and the two tests of the guard against foreign ports.
import pytest

from homemy_state_estimation.hwt601_protocol import (
    append_crc, Hwt601ModbusException, Hwt601ProtocolError)
from homemy_state_estimation.hwt601_transport import (
    Hwt601SerialTransport, Hwt601TransportError)


class FakeSerial:
    instances = []

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.is_open = True
        self.written = []
        registers = (1, 2, 3, 4, 5, 6)
        payload = bytearray((0x50, 0x03, len(registers) * 2))
        for register in registers:
            payload.extend((register >> 8, register & 0xFF))
        self.response = bytearray(append_crc(bytes(payload)))
        self.__class__.instances.append(self)

    def reset_input_buffer(self):
        pass

    def write(self, payload):
        self.written.append(payload)
        return len(payload)

    def flush(self):
        raise AssertionError('Unbounded tcdrain must not be called')

    def read(self, length):
        result = bytes(self.response[:length])
        del self.response[:length]
        return result

    def close(self):
        self.is_open = False


def test_transport_opens_exclusively_and_only_sends_read_request():
    FakeSerial.instances.clear()
    transport = Hwt601SerialTransport(
        '/dev/homemy_imu', 115200, 0.03, 0x50,
        serial_factory=FakeSerial)

    transport.open()
    registers = transport.read_motion_registers()
    serial_port = FakeSerial.instances[-1]

    assert serial_port.kwargs['exclusive'] is True
    assert serial_port.kwargs['port'] == '/dev/homemy_imu'
    assert serial_port.written == [bytes.fromhex('50 03 00 34 00 06 89 87')]
    assert serial_port.written[0][1] == 0x03
    assert registers == (1, 2, 3, 4, 5, 6)


@pytest.fixture
def link():
    with Hwt601SerialTransport('/dev/homemy_imu', 115200, 0.03, 0x50,
                              serial_factory=FakeSerial) as transport:
        yield transport


@pytest.mark.parametrize('refuses', [None, ValueError, OSError])
def test_the_adapter_is_told_to_hurry_and_may_refuse(refuses):
    """An FTDI chip gathers answers for up to 16 ms. A pseudo-terminal and other chips do not know the setting."""
    told = []

    class Adapter(FakeSerial):
        def set_low_latency_mode(self, on):
            told.append(on)
            if refuses is not None:
                raise refuses('unknown')

    transport = Hwt601SerialTransport('/dev/homemy_imu', 115200, 0.03, 0x50, serial_factory=Adapter)
    transport.open()
    assert told == [True] and transport.is_open


def test_fragmented_reply_is_reassembled(link):
    original = link._serial.read
    link._serial.read = lambda length: original(min(length, 1))
    assert link.read_motion_registers() == (1, 2, 3, 4, 5, 6)


@pytest.mark.parametrize('header', [b'\x50\x03\xff', b'\x01\x03\x0c',
                                   b'\x55\x51\x00', b'\x50\x84\x01'])
def test_bad_header_rejected_before_reading_payload(link, header):
    link._serial.response = bytearray(header + b'untouched')
    with pytest.raises(Hwt601TransportError):
        link.read_motion_registers()
    assert link._serial.response == b'untouched'


def test_truncated_crc_and_device_exception(link):
    link._serial.response = bytearray(b'\x50\x03\x0c\x00')
    with pytest.raises(Hwt601TransportError):
        link.read_motion_registers()
    link._serial.response = bytearray(append_crc(b'\x50\x83\x02'))
    with pytest.raises(Hwt601ModbusException):
        link.read_motion_registers()
    link._serial.response = bytearray(b'\x50\x03\x0c' + b'\x00' * 14)
    with pytest.raises(Hwt601ProtocolError, match='CRC'):
        link.read_motion_registers()


def test_total_deadline_also_bounds_slow_fragment_stream(link, monkeypatch):
    from homemy_state_estimation import hwt601_transport as module
    now = [100.0]
    monkeypatch.setattr(module.time, 'monotonic', lambda: now[0])
    original = link._serial.read

    def slow_read(length):
        now[0] += 0.02
        return original(1)

    link._serial.read = slow_read
    with pytest.raises(Hwt601TransportError):
        link.read_motion_registers()
    assert now[0] < 100.05  # No timeout reset for each of the 17 bytes.


def test_io_and_short_write_fail_closed(link):
    def failed_read(_length):
        raise OSError('USB disconnected')

    link._serial.read = failed_read
    with pytest.raises(Hwt601TransportError, match='Lesefehler'):
        link.read_motion_registers()
    link._serial.write = lambda payload: 2
    with pytest.raises(Hwt601TransportError, match='unvollstaendige'):
        link.read_motion_registers()


@pytest.mark.parametrize('timeout', [0, -1, float('nan'), float('inf')])
def test_bad_timeout_is_rejected(timeout):
    with pytest.raises(ValueError):
        Hwt601SerialTransport('/dev/homemy_imu', 115200, timeout, 0x50)


@pytest.mark.parametrize('port', ['/dev/homemy_drive', '/dev/homemy_lidar'])
def test_another_devices_port_is_refused_before_serial_factory_is_called(port):
    before = len(FakeSerial.instances)
    link = Hwt601SerialTransport(port, 115200, 0.03, 0x50,
                                serial_factory=FakeSerial)
    with pytest.raises(Hwt601TransportError, match='gesperrt'):
        link.open()
    assert len(FakeSerial.instances) == before


def test_another_devices_port_is_refused_under_any_name(tmp_path):
    """The same device behind a second name is still the drive's bus."""
    device = tmp_path / 'ttyUSB3'
    device.write_text('')
    drive_alias = tmp_path / 'homemy_drive'
    drive_alias.symlink_to(device)
    other_name = tmp_path / 'my_imu'
    other_name.symlink_to(device)
    before = len(FakeSerial.instances)
    link = Hwt601SerialTransport(str(other_name), 115200, 0.03, 0x50,
                                serial_factory=FakeSerial,
                                forbidden_ports=(str(drive_alias),))
    with pytest.raises(Hwt601TransportError, match='gesperrt'):
        link.open()
    with pytest.raises(Hwt601TransportError, match='gesperrt'):
        Hwt601SerialTransport(str(device), 115200, 0.03, 0x50,
                              serial_factory=FakeSerial,
                              forbidden_ports=(str(drive_alias),)).open()
    assert len(FakeSerial.instances) == before


@pytest.mark.parametrize('response,classification,phase,received',[
    (b'', 'header_missing','header',0),
    (b'\x50\x03\x0c', 'payload_missing','payload',0),
    (b'\x50\x03\x0c\x00\x00', 'partial_response','payload',2),
])
def test_timeout_diagnostic_distinguishes_actual_phase_bytes(link,response,classification,phase,received):
    link._serial.response=bytearray(response)
    with pytest.raises(Hwt601TransportError) as e:link.read_motion_registers()
    assert not e.value.hard_fault
    d=e.value.diagnostic
    assert d['classification']==classification and d['phase']==phase
    assert d['phase_received_bytes']==received
    assert d['header_received_bytes']==(0 if phase=='header' else 3)


def test_complete_payload_returned_late_is_not_parsed_or_restamped(link,monkeypatch):
    from homemy_state_estimation import hwt601_transport as module
    now=[100.];monkeypatch.setattr(module.time,'monotonic',lambda:now[0])
    read=link._serial.read
    def late(length):
        b=read(length)
        if length==14:now[0]=100.04
        return b
    link._serial.read=late
    with pytest.raises(Hwt601TransportError) as e:link.read_motion_registers()
    assert e.value.diagnostic['classification']=='complete_response_after_deadline'
    assert e.value.diagnostic['phase_received_bytes']==14
    assert link.last_reply_received_monotonic_s is None


def test_on_time_frame_with_late_processing_is_a_separate_deadline_case(link,monkeypatch):
    from homemy_state_estimation import hwt601_transport as module
    now=[100.];monkeypatch.setattr(module.time,'monotonic',lambda:now[0])
    parse=module.parse_read_holding_response
    def slow(*args):
        result=parse(*args);now[0]=100.04;return result
    monkeypatch.setattr(module,'parse_read_holding_response',slow)
    with pytest.raises(Hwt601TransportError) as e:link.read_motion_registers()
    assert e.value.diagnostic['classification']=='processing_after_deadline'
    assert e.value.diagnostic['frame_bytes']==17
    assert e.value.diagnostic['reply_received_monotonic_s']==100.


def test_alias_generation_change_is_hard_not_another_timeout(link,monkeypatch):
    monkeypatch.setattr(link,'_identity',lambda:('/dev/replaced',(1,2)))
    with pytest.raises(Hwt601TransportError) as e:link.read_motion_registers()
    assert e.value.hard_fault


def test_device_generation_change_during_complete_reply_is_hard(link, monkeypatch):
    identity=link._bound_identity
    calls=[0]
    def observed_identity():
        calls[0]+=1
        return identity if calls[0]==1 else ('different-device',None)
    monkeypatch.setattr(link,'_identity',observed_identity)
    with pytest.raises(Hwt601TransportError,match='waehrend Antwort') as error:
        link.read_motion_registers()
    assert error.value.hard_fault
    assert link.last_reply_received_monotonic_s is None
