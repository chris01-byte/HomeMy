# Uebernommen aus Roboter_ws src/base_hardware/test/test_base_hardware_node_contract.py, Commit 05439c7.
#!/usr/bin/env python3
"""ROS-freie Vertragspruefungen fuer den Node-Adapter.

Die eigentliche Mathematik wird in test_encoder_odometry.py dynamisch getestet.
Hier werden sicherheitskritische Verdrahtungen geprueft, ohne rclpy zu importieren.
"""

import ast
import json
import math
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
import unittest


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

from homemy_drivebase.encoder_odometry import EncoderOdometry  # noqa: E402
from homemy_drivebase.position_steps import WheelSteps  # noqa: E402

NODE_PATH = PACKAGE_ROOT / 'homemy_drivebase' / 'drivebase_node.py'
CONFIG_PATH = PACKAGE_ROOT / 'config' / 'homemy_drivebase.yaml'


def method_source(name):
    source = NODE_PATH.read_text(encoding='utf-8')
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return ast.get_source_segment(source, node)
    raise AssertionError(f'Methode {name} fehlt')


def method_class(*names):
    """Kompiliert ausgewaehlte Node-Methoden in eine ROS-freie Testklasse."""
    source = NODE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source)
    wanted = set(names) | {'_sign_of_life', '_judge_who_turns_on', '_name_of', '_may_write_again', '_write'}    # die ruft fast jede andere
    methods = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name in wanted]
    if {method.name for method in methods} != wanted:
        raise AssertionError(f'Methoden fehlen: {wanted - {m.name for m in methods}}')
    dummy = ast.ClassDef(
        name="Dummy", bases=[], keywords=[], body=methods, decorator_list=[])

    class AnnotationCommand:
        def __init__(self, *_args):
            self.v_left_mps = 0.0
            self.v_right_mps = 0.0
            self.rpm_left = 0.0
            self.rpm_right = 0.0

    class UpdateResult:
        def __init__(self, *args):
            self.args = args
    namespace = {
        'WheelCommand': AnnotationCommand, 'EncoderUpdate': UpdateResult,
        'time': time, 'math': math, 'Twist': object,
        'json': json, 'os': os, 're': re, 'tempfile': tempfile, 'Path': Path}
    module = ast.fix_missing_locations(ast.Module(body=[dummy], type_ignores=[]))
    exec(compile(module, str(NODE_PATH), "exec"), namespace)
    namespace["Dummy"].motor_guard = None
    namespace["Dummy"].started = frozenset()
    namespace["Dummy"].steps, namespace["Dummy"].steps_brake_at = False, None
    namespace["Dummy"].left_motor_id, namespace["Dummy"].right_motor_id = 1, 2
    return namespace["Dummy"]


class FakeResponse:
    def __init__(self, registers, error=False):
        self.registers = registers
        self.error = error

    def isError(self):
        return self.error


class FakeClient:
    def __init__(self, accepted_keyword="device_id", registers=(1, 2, 3)):
        self.accepted_keyword = accepted_keyword
        self.registers = list(registers)
        self.calls = []

    def read_holding_registers(self, address, count=1, **kwargs):
        key = next(iter(kwargs))
        self.calls.append((address, count, key, kwargs[key]))
        if key != self.accepted_keyword:
            raise TypeError(key)
        return FakeResponse(self.registers)


class Logger:
    def error(self, *_args, **_kwargs):
        pass

    def warn(self, *_args, **_kwargs):
        pass

    def info(self, *_args, **_kwargs):
        pass


class Watch:
    """Merkt sich, was dem Waechter gesagt wurde (follow_watch.py)."""

    def __init__(self, blames=None, stands=True):
        self.heard, self.blames, self.forgot, self.stand, self.asked = [], blames, 0, stands, []

    def told(self, _now, left_rpm, right_rpm, _until):
        self.heard.append((left_rpm, right_rpm))

    def measured(self, _now, _left, _right, _took_s):
        return self.blames

    def forget(self):
        self.forgot += 1

    def stands(self, since, _wheels=(1, 2)):
        self.asked.append(since)
        return self.stand


class Tracker:
    def __init__(self):
        self.initialized = True
        self.reset_calls = self.catch_up_calls = 0

    def reset_baseline(self):
        self.initialized = False
        self.reset_calls += 1

    def catch_up(self):
        self.catch_up_calls += 1


class NodeSafetyContractTests(unittest.TestCase):

    def test_node_source_is_valid_python(self):
        ast.parse(NODE_PATH.read_text(encoding='utf-8'))

    def test_real_update_reads_encoder_before_motion_write(self):
        source = method_source('_update')
        self.assertLess(
            source.index('self._poll_encoder_feedback('),
            min(source.index(f'self._send_rs485_{how}(self.active_wheel_cmd)') for how in ('velocity', 'steps')),
        )
        self.assertIn('motion_allowed = self._encoder_motion_allowed()', source)

    def test_real_encoder_mode_never_integrates_command(self):
        source = method_source('_update')
        encoder_branch = source.split(
            'elif self.odometry_source == "encoder_position":', 1)[1].split(
                'elif self.feedback_ok', 1)[0]
        self.assertNotIn('_integrate_odom', encoder_branch)
        self.assertIn('_encoder_twist()', encoder_branch)

    def test_position_and_speed_are_one_fc03_block(self):
        source = method_source('_read_motor_feedback')
        self.assertIn(
            'self._read_registers(motor_id, self.encoder_position_register, 3)',
            source,
        )
        read_source = method_source('_read_registers')
        self.assertIn('read_holding_registers', read_source)
        self.assertNotIn('write_register', read_source)

    def test_node_fc03_adapter_supports_all_pymodbus_keywords(self):
        adapter = method_class("_read_registers")
        for keyword in ("device_id", "slave", "unit"):
            with self.subTest(keyword=keyword):
                node = adapter()
                node.modbus_client = FakeClient(keyword, (10, 20, 30))
                node.rs485_ready = True
                node.encoder_connection_initialized = True
                node.encoder_feedback_ok = True
                node.feedback_ok = True
                node.meas_v = 0.0
                node.meas_w = 0.0
                node.encoder_last_failure_reason = ''
                node.modbus_read_failures = 0
                node.encoder_failure_stop_count = 5
                node._handle_bus_read_failure = lambda _reason: None
                self.assertEqual(
                    node._read_registers(2, 0x000A, 3), [10, 20, 30])
                self.assertEqual(
                    node.modbus_client.calls[-1], (0x000A, 3, keyword, 2))

    def test_node_fc03_adapter_rejects_short_response(self):
        adapter = method_class("_read_registers", "_note_modbus_read_failure")
        node = adapter()
        node.modbus_client = FakeClient("device_id", (10, 20))
        node.rs485_ready = True
        node.encoder_connection_initialized = True
        node.encoder_feedback_ok = True
        node.feedback_ok = True
        node.meas_v = 0.0
        node.meas_w = 0.0
        node.encoder_last_failure_reason = ''
        node.modbus_read_failures = 0
        node.encoder_failure_stop_count = 5
        escalated = []
        node._handle_bus_read_failure = escalated.append
        self.assertIsNone(node._read_registers(1, 0x000A, 3))
        self.assertTrue(node.rs485_ready)
        self.assertEqual(node.modbus_read_failures, 1)
        self.assertEqual(escalated, [])

    def test_stop_failure_is_not_recorded_as_success(self):
        adapter = method_class(
            '_stop_both_motors', '_write_motor_stop', '_mark_bus_fault', '_name_of')
        node = adapter()
        node.started, node.cannot_stop_since = {1, 2}, None
        node.rs485_ready = True
        node.left_motor_id = 1
        node.right_motor_id = 2
        node.command_register = 0x0027
        node.stop_value = 0x0100
        node.last_sent_left_rpm = 10.0
        node.last_sent_right_rpm = 10.0
        node.encoder_connection_initialized = True
        node.encoder_feedback_ok = True
        node.feedback_ok = True
        node.meas_v = 0.1
        node.meas_w = 0.0
        node.encoder_last_failure_reason = ''
        node.get_logger = lambda: Logger()
        node._write_register = lambda *_args: False

        self.assertFalse(node._stop_both_motors())
        self.assertFalse(node.rs485_ready)
        self.assertNotEqual(node.last_sent_left_rpm, 0.0)
        self.assertNotEqual(node.last_sent_right_rpm, 0.0)
        self.assertEqual(node.encoder_last_failure_reason, 'stop_nicht_bestaetigt')
        self.assertEqual(node.cannot_stop, 'both')

    def test_a_motor_that_does_not_answer_the_stop_is_asked_twice_and_then_named(self):
        for answers, cannot_stop, asked in (
                ({1: [True], 2: [True]}, None, [1, 2]),
                ({1: [False, True], 2: [True]}, None, [1, 2, 1]),               # eine Antwort ging verloren
                ({1: [False, False], 2: [True]}, 'left', [1, 2, 1]),            # Leitung gerissen
                ({1: [True], 2: [False, False]}, 'right', [1, 2, 2])):
            with self.subTest(answers=str(answers)):
                node = method_class('_stop_both_motors', '_write_motor_stop', '_name_of')()
                node.rs485_ready, node.left_motor_id, node.right_motor_id = True, 1, 2
                node.command_register, node.stop_value, node.started = 0x0027, 0x0100, {1, 2}
                node.get_logger, node._mark_bus_fault, node._note_confirmed = (lambda: Logger()), (lambda _why: None), (lambda *_rpm: None)
                node.cannot_stop_since = 5.0                                    # von einem frueheren Mal
                calls = []
                node._write_register = lambda motor, *_rest: calls.append(motor) or answers[motor].pop(0)
                self.assertEqual(node._stop_both_motors(force=True), cannot_stop is None)
                self.assertEqual((node.cannot_stop, calls), (cannot_stop, asked))
                self.assertEqual(node.cannot_stop_since, 5.0 if cannot_stop else None)

    def test_a_motor_that_never_started_does_not_go_on_turning(self):
        node = method_class('_stop_both_motors', '_write_motor_stop', '_name_of')()
        node.rs485_ready, node.left_motor_id, node.right_motor_id = True, 1, 2
        node.command_register, node.stop_value, node.started = 0x0027, 0x0100, set()
        node.get_logger, node._mark_bus_fault, node._write_register = (lambda: Logger()), (lambda _why: None), (lambda *_order: False)
        node.cannot_stop_since = None
        self.assertFalse(node._stop_both_motors(force=True))                    # etwa vor dem Einschalten der Motoren
        self.assertIsNone(node.cannot_stop)

    def test_setpoints_for_both_motors_precede_any_start(self):
        adapter = method_class(
            '_send_rs485_velocity', '_write_motor_setpoint', '_note_confirmed',
            '_write_motor_start', '_quantize_motor_rpm', '_clamp')
        node = adapter()
        node.rs485_ready = True
        node.started = set()
        node.last_modbus_write = 0.0
        node.modbus_write_period_s = 0.0
        node.confirmed_at, node.ramp_wait_s = 0.0, 0.087
        node.gear_ratio = 1.0
        node.max_motor_rpm = 700.0
        node.left_motor_id = 1
        node.right_motor_id = 2
        node.rpm_scale = 1.0
        node.rpm_register = 0x001D
        node.command_register = 0x0027
        node.velocity_start_value = 2
        node.last_sent_left_rpm = None
        node.last_sent_right_rpm = None
        node._handle_drive_write_failure = lambda stage: self.fail(stage)
        node.follow_watch, node.invert_left, node.invert_right = Watch(), False, True
        node._command_timed_out = lambda: False  # vor und zwischen Starts
        calls = []
        node._write_register = lambda motor, address, value: (
            calls.append((motor, address, value)) or True)
        command = type('Command', (), {'rpm_left': 10.0, 'rpm_right': 20.0})()

        self.assertTrue(node._send_rs485_velocity(command))
        self.assertEqual(
            [(motor, address) for motor, address, _ in calls],
            [(1, 0x001D), (2, 0x001D), (1, 0x0027), (2, 0x0027)],
        )
        self.assertEqual(node.started, {1, 2})
        self.assertEqual(node.follow_watch.heard, [(10.0, -20.0)])      # vorwaerts positiv, auch rechts

    def test_unchanged_running_setpoint_does_not_restart_ramp(self):
        adapter = method_class(
            '_send_rs485_velocity', '_write_motor_setpoint',
            '_write_motor_start', '_quantize_motor_rpm', '_clamp')
        node = adapter()
        node.rs485_ready = True
        node.last_modbus_write = 0.0
        node.modbus_write_period_s = 0.0
        node.confirmed_at, node.ramp_wait_s = 0.0, 0.087
        node.gear_ratio = 1.0
        node.max_motor_rpm = 700.0
        node.left_motor_id = 1
        node.right_motor_id = 2
        node.rpm_scale = 1.0
        node.rpm_register = 0x001D
        node.command_register = 0x0027
        node.velocity_start_value = 2
        node.last_sent_left_rpm = 10.0
        node.last_sent_right_rpm = 20.0
        node._handle_drive_write_failure = lambda stage: self.fail(stage)
        node._command_timed_out = lambda: False
        calls = []
        node._write_register = lambda motor, address, value: (
            calls.append((motor, address, value)) or True)
        command = type('Command', (), {'rpm_left': 10.0, 'rpm_right': 20.0})()

        self.assertTrue(node._send_rs485_velocity(command))
        self.assertEqual(calls, [])

    def test_running_speed_change_updates_setpoints_without_restart(self):
        adapter = method_class(
            '_send_rs485_velocity', '_write_motor_setpoint', '_note_confirmed',
            '_write_motor_start', '_quantize_motor_rpm', '_clamp')
        node = adapter()
        node.rs485_ready = True
        node.last_modbus_write = 0.0
        node.modbus_write_period_s = 0.0
        node.confirmed_at, node.ramp_wait_s = 0.0, 0.087
        node.gear_ratio = 1.0
        node.max_motor_rpm = 700.0
        node.left_motor_id = 1
        node.right_motor_id = 2
        node.rpm_scale = 1.0
        node.rpm_register = 0x001D
        node.command_register = 0x0027
        node.velocity_start_value = 2
        node.last_sent_left_rpm = 10.0
        node.last_sent_right_rpm = 20.0
        node._handle_drive_write_failure = lambda stage: self.fail(stage)
        node.follow_watch, node.invert_left, node.invert_right = Watch(), False, True
        node._command_timed_out = lambda: False
        calls = []
        node._write_register = lambda motor, address, value: (
            calls.append((motor, address, value)) or True)
        command = type('Command', (), {'rpm_left': 15.0, 'rpm_right': 25.0})()

        self.assertTrue(node._send_rs485_velocity(command))
        self.assertEqual(
            calls,
            [(1, 0x001D, 15), (2, 0x001D, 25)],
        )
        self.assertEqual(node.last_sent_left_rpm, 15.0)
        self.assertEqual(node.last_sent_right_rpm, 25.0)
        self.assertEqual(node.follow_watch.heard, [(15.0, -25.0)])      # vorwaerts positiv, auch rechts

    def test_no_new_speed_before_the_motors_have_reached_the_last_one_or_stand(self):
        """Der Motor rechnet jede Rampe vom vorigen Sollwert aus. Kam der naechste zu frueh, schlich ein Rad noch nach 1,2 s."""
        node = method_class('_send_rs485_velocity', '_write_motor_setpoint', '_note_confirmed', '_write_motor_start', '_stop_both_motors',
                            '_write_motor_stop', '_name_of', '_quantize_motor_rpm', '_clamp')()
        node.rs485_ready, node.last_modbus_write, node.modbus_write_period_s = True, 0.0, 0.0
        node.confirmed_at, node.ramp_wait_s = 0.0, 0.05
        node.gear_ratio, node.max_motor_rpm, node.rpm_scale = 1.0, 700.0, 1.0
        node.left_motor_id, node.right_motor_id, node.invert_left, node.invert_right = 1, 2, False, False
        node.rpm_register, node.command_register, node.velocity_start_value, node.stop_value = 0x001D, 0x0027, 2, 0x0100
        node.last_sent_left_rpm, node.last_sent_right_rpm = 10.0, 10.0
        node.started, node.follow_watch, node._command_timed_out = {1, 2}, Watch(stands=False), lambda: False
        node.odometry_source, node.stand_wait_s = 'encoder_position', 0.12
        writes = []
        node._write_register = lambda *order: writes.append(order) or True
        turn = type('Command', (), {'rpm_left': -5.0, 'rpm_right': 5.0})()
        self.assertTrue(node._stop_both_motors(force=True))
        stopped = len(writes)
        self.assertTrue(node._send_rs485_velocity(turn))            # der naechste Durchlauf nach 20 ms
        self.assertEqual(len(writes), stopped)
        time.sleep(0.055)
        self.assertTrue(node._send_rs485_velocity(turn))            # die Rampe waere fertig, aber die Raeder drehen sich noch
        self.assertEqual(len(writes), stopped)
        self.assertAlmostEqual(node.follow_watch.asked[-1], node.confirmed_at + 0.1)
        node.follow_watch.stand = True
        self.assertTrue(node._send_rs485_velocity(turn))
        self.assertGreater(len(writes), stopped)
        faster = type('Command', (), {'rpm_left': -6.0, 'rpm_right': 6.0})()
        sent = len(writes)
        self.assertTrue(node._send_rs485_velocity(faster))
        self.assertEqual(len(writes), sent)
        self.assertTrue(node._stop_both_motors(force=True))         # der Halt wartet nie
        self.assertEqual(len(writes), sent + 2)
        node.follow_watch.stand = False                             # und auf Raeder, die nie zur Ruhe kommen, wartet er nicht ewig
        time.sleep(0.125)
        self.assertTrue(node._send_rs485_velocity(faster))
        self.assertGreater(len(writes), sent + 2)
        self.assertTrue(node._stop_both_motors(force=True))
        node.odometry_source, sent = 'speed', len(writes)  # ohne Geber gibt es nichts abzuwarten
        time.sleep(0.055)
        self.assertTrue(node._send_rs485_velocity(turn))
        self.assertGreater(len(writes), sent)

    def step_node(self):
        """In Schritten, beide Raeder stehen bei Zaehler 1000 und 2000. Rechts ist gespiegelt eingebaut."""
        node = method_class('_send_rs485_steps', '_write_motor_target', '_write_motor_start', '_write_motor_stop', '_note_confirmed',
                            '_stop_both_motors', '_send_stop_if_needed', '_forget_who_stands_by_now', '_quantize_motor_rpm', '_clamp')()
        node.step_alone_rpm = 15.0
        node.rs485_ready, node.steps, node.last_modbus_write, node.modbus_write_period_s = True, True, 0.0, 0.0
        node.confirmed_at, node.ramp_wait_s, node.stand_wait_s = 0.0, 0.0, 1.0
        node.gear_ratio, node.max_motor_rpm, node.rpm_scale = 1.0, 700.0, 1.0
        node.invert_left, node.invert_right = False, True
        node.step_speed_register, node.command_register, node.step_start_value, node.stop_value = 0x23, 0x27, 0x0D, 0x100
        node.wheel_steps = {motor: WheelSteps(1000.0, 0.35, 0.1, 0.099) for motor in (1, 2)}
        node.encoder_left_feedback, node.encoder_right_feedback = SimpleNamespace(position_u32=1000), SimpleNamespace(position_u32=2000)
        node.encoder_left_high_word_first, node.encoder_right_high_word_first = True, False
        node.encoder_last_success = time.monotonic()
        node.started, node.stands_at, node.steps_brake_at, node.late_steps = set(), {}, None, 0
        node.cannot_stop = node.cannot_stop_since = None
        node.last_sent_left_rpm = node.last_sent_right_rpm = 0.0
        node.follow_watch, node._command_timed_out = Watch(stands=True), lambda: False
        node.get_logger, node.failed = (lambda: Logger()), []
        node._handle_drive_write_failure = node.failed.append
        node._mark_bus_fault = lambda reason: node.failed.append(reason)
        node.sent, node.deaf = [], set()
        node._write_register = lambda motor, register, value: node.sent.append((motor, register, value)) or motor not in node.deaf
        node._write_registers = lambda motor, register, values: node.sent.append((motor, register, values)) or motor not in node.deaf
        return node

    @staticmethod
    def wheels(left, right):
        return SimpleNamespace(rpm_left=float(left), rpm_right=float(right))

    def test_in_steps_both_motors_get_their_target_before_one_starts_and_a_new_one_every_time(self):
        node = self.step_node()
        self.assertTrue(node._send_rs485_steps(self.wheels(120, -120)))
        # 120 U/min sind 2000 Zaehler je Sekunde, in 0,35 s also 700. Rechts steht das niedrige Wort zuerst.
        self.assertEqual(node.sent, [(1, 0x23, (120, 0, 1700)), (2, 0x23, (120, 1300, 0)), (1, 0x27, 0x0D), (2, 0x27, 0x0D)])
        self.assertEqual((node.started, node.follow_watch.heard), ({1, 2}, [(120.0, 120.0)]))       # vorwaerts positiv, auch rechts
        node.encoder_left_feedback.position_u32, node.encoder_last_success = 1200, time.monotonic()
        node.sent.clear()
        self.assertTrue(node._send_rs485_steps(self.wheels(120, -120)))                             # dasselbe Tempo, ein neues Ziel
        self.assertEqual([order[:2] for order in node.sent], [(1, 0x23), (2, 0x23), (1, 0x27), (2, 0x27)])
        self.assertAlmostEqual(node.sent[0][2][2], 1900, delta=4)

    def test_in_steps_both_wheels_wait_when_one_alone_would_turn_the_robot_the_wrong_way(self):
        """Vom Drehen geradeaus: Eines fuhr voraus, waehrend das andere erst anhielt, und der Roboter schwenkte um 6 bis 9 Grad weiter."""
        node = self.step_node()
        node._send_rs485_steps(self.wheels(60, 60))         # dreht sich, denn rechts ist gespiegelt
        node.follow_watch.stand = False
        ahead = self.wheels(60, -60)
        # Auch dieser Halt wartet die letzte Rampe ab: Gleich nach einem winzigen Sollwert rollte das Rad sonst fast 1 s lang aus.
        node.modbus_write_period_s = 10.0
        node.sent.clear()
        self.assertTrue(node._send_rs485_steps(ahead))
        self.assertEqual(node.sent, [])
        node.modbus_write_period_s = 0.0
        self.assertTrue(node._send_rs485_steps(ahead))
        self.assertEqual(node.sent, [(1, 0x27, 0x100), (2, 0x27, 0x100)])
        self.assertEqual((node.started, node.follow_watch.heard[-1]), (set(), (0.0, 0.0)))
        node.sent.clear()
        self.assertTrue(node._send_rs485_steps(ahead))                                              # sie rollen noch aus
        self.assertEqual(node.sent, [])
        node.follow_watch.stand = True
        self.assertTrue(node._send_rs485_steps(ahead))
        self.assertEqual([order[:2] for order in node.sent], [(1, 0x23), (2, 0x23), (1, 0x27), (2, 0x27)])
        self.assertEqual(node.sent[0][2], (60, 0, 1000 + 350))

    def test_in_steps_the_other_wheel_goes_on_when_it_helps_to_turn(self):
        """Vom Geradeausfahren ins Drehen: Standen beide, fehlten nach jedem Wechsel 7 statt 5 Grad, mit Drehzahlen sind es 3."""
        for command in ((-60, -60), (60, 60)):              # links herum haelt das linke Rad an, rechts herum das rechte
            node = self.step_node()
            node._send_rs485_steps(self.wheels(60, -60))
            node.follow_watch.stand = False
            turns_round, goes_on = (1, 2) if command[0] < 0 else (2, 1)
            for _ in range(2):
                node.sent.clear()
                self.assertTrue(node._send_rs485_steps(self.wheels(*command)))
                self.assertEqual([order[:2] for order in node.sent if order[0] == goes_on], [(goes_on, 0x23), (goes_on, 0x27)])
            self.assertEqual([order for order in node.sent if order[0] == turns_round], [])         # es bekam seinen Halt beim ersten Mal
            self.assertEqual(node.started, {goes_on})

    def test_steps_that_stop_too_late_or_stutter_are_refused_at_the_start(self):
        """Ohne neues Ziel muessen die Raeder nach 0,5 s stehen, und kein Motor darf bremsen, bevor das naechste kommen kann."""
        for changed, complaint in (({}, None), ({'motion_mode': 'speed', 'steps': False, 'step_lead_s': 9.0}, None),
                                   ({'step_lead_s': 0.46}, 'zu gross'), ({'step_lead_s': math.nan}, 'zu gross'),
                                   ({'step_lead_s': 0.19}, 'zu klein'), ({'step_react_s': 0.0}, 'zu klein'),
                                   ({'step_alone_rpm': math.nan}, 'step_alone_rpm'), ({'step_alone_rpm': -1.0}, 'step_alone_rpm'),
                                   ({'odometry_source': 'speed'}, 'encoder_position'), ({'motion_mode': 'position'}, 'motion_mode')):
            node = method_class('_validate_parameters')()
            for name in set(re.findall(r'self\.(\w+)', method_source('_validate_parameters'))):
                setattr(node, name, 1)
            node.right_motor_id, node.use_sim_time, node.decel_ms, node.modbus_write_period_s = 2, False, 100, 0.10
            node.motion_mode, node.steps, node.odometry_source = 'steps', True, 'encoder_position'
            node.step_lead_s, node.step_react_s, node.step_alone_rpm = 0.35, 0.10, 15.0
            for name, value in changed.items():
                setattr(node, name, value)
            with self.subTest(changed=changed):
                if complaint is None:
                    node._validate_parameters()
                else:
                    self.assertRaisesRegex(ValueError, complaint, node._validate_parameters)

    def test_in_steps_nobody_waits_when_all_is_slow(self):
        """So langsam ist der Schwenk kaum groesser als mit Drehzahlen. Mit dem gemeinsamen Halt stand HomeMY in 200 s Fahrt 35-mal kurz
        still, ohne 4-mal."""
        node = self.step_node()
        node._send_rs485_steps(self.wheels(14, 14))
        node.follow_watch.stand = False
        for _ in range(2):
            node.sent.clear()
            self.assertTrue(node._send_rs485_steps(self.wheels(14, -14)))
            self.assertEqual([order[:2] for order in node.sent if order[0] == 1], [(1, 0x23), (1, 0x27)])
        self.assertEqual([order for order in node.sent if order[0] == 2], [])
        node.follow_watch.stand = True
        node.sent.clear()
        self.assertTrue(node._send_rs485_steps(self.wheels(14, -14)))
        self.assertEqual([order[:2] for order in node.sent], [(1, 0x23), (2, 0x23), (1, 0x27), (2, 0x27)])

    def test_in_steps_no_motor_starts_after_a_failed_target_or_an_old_command(self):
        for deaf, sent in (({2}, 2), (set(), 2)):
            with self.subTest(deaf=deaf):
                node = self.step_node()
                node.deaf, node._command_timed_out = deaf, lambda deaf=deaf: not deaf
                stops = []
                node._stop_both_motors = lambda force, stops=stops: stops.append(force) or True
                self.assertFalse(node._send_rs485_steps(self.wheels(60, 60)))
                self.assertEqual((len(node.sent), node.started), (sent, set()))
                self.assertEqual((node.failed, stops), (['ziel'], []) if deaf else ([], [True]))

    def test_in_steps_a_motor_that_does_not_hear_the_stop_turns_on_only_until_its_target(self):
        node = self.step_node()
        node._send_rs485_steps(self.wheels(60, 60))
        node.deaf = {2}
        self.assertFalse(node._stop_both_motors(force=True))
        self.assertEqual((node.cannot_stop, node.started), ('right', {2}))
        node._forget_who_stands_by_now()
        self.assertEqual(node.cannot_stop, 'right')
        node.stands_at[2] -= 0.46                           # 0,35 s bis zum Ziel und eine Rampe
        node._forget_who_stands_by_now()
        self.assertEqual((node.cannot_stop, node.cannot_stop_since, node.started), (None, None, set()))
        node.started = {1}                                  # vom vorigen Treiber: Niemand weiss, ob der in Schritten fuhr
        node.stands_at = {}
        node._forget_who_stands_by_now()
        self.assertEqual(node.started, {1})

    def test_in_steps_a_zero_command_stops_at_once_and_not_only_in_the_next_round(self):
        for steps, live, command, stops in ((True, True, (0.0, 0.0), 1), (True, True, (0.1, 0.0), 0), (True, False, (0.0, 0.0), 0),
                                            (False, True, (0.0, 0.0), 0)):
            with self.subTest(steps=steps, live=live, command=command):
                node, sent = self.power_node(), []
                node.steps, node.dry_run, node.allow_rs485 = steps, not live, live
                node._send_stop_if_needed = lambda sent=sent: sent.append('stop')
                node._on_cmd_vel(self.command(*command))
                self.assertEqual(len(sent), stops)

    def test_in_steps_it_counts_how_often_the_next_target_came_too_late(self):
        node = self.step_node()
        node._send_rs485_steps(self.wheels(60, 60))
        node._send_rs485_steps(self.wheels(60, 60))
        self.assertEqual(node.late_steps, 0)
        node.steps_brake_at -= 0.31
        node._send_rs485_steps(self.wheels(60, 60))
        self.assertEqual(node.late_steps, 1)
        node._stop_both_motors(force=True)
        self.assertIsNone(node.steps_brake_at)              # im Stand kommt nichts zu spaet

    def test_failed_setpoint_never_sends_a_start(self):
        adapter = method_class(
            '_send_rs485_velocity', '_write_motor_setpoint',
            '_write_motor_start', '_quantize_motor_rpm', '_clamp')
        node = adapter()
        node.rs485_ready = True
        node.last_modbus_write = 0.0
        node.modbus_write_period_s = 0.0
        node.confirmed_at, node.ramp_wait_s = 0.0, 0.087
        node.gear_ratio = 1.0
        node.max_motor_rpm = 700.0
        node.left_motor_id = 1
        node.right_motor_id = 2
        node.rpm_scale = 1.0
        node.rpm_register = 0x001D
        node.command_register = 0x0027
        node.velocity_start_value = 2
        node.last_sent_left_rpm = None
        node.last_sent_right_rpm = None
        failures = []
        node._command_timed_out = lambda: False
        node._handle_drive_write_failure = failures.append
        calls = []
        node._write_register = lambda motor, address, value: (
            calls.append((motor, address, value)) or False)
        command = type('Command', (), {'rpm_left': 10.0, 'rpm_right': 20.0})()

        self.assertFalse(node._send_rs485_velocity(command))
        self.assertEqual(calls, [(1, 0x001D, 10)])
        self.assertEqual(failures, ['sollwert_links'])

    def test_command_expiring_during_setpoint_writes_never_starts(self):
        adapter = method_class(
            '_send_rs485_velocity', '_write_motor_setpoint',
            '_write_motor_start', '_quantize_motor_rpm', '_clamp')
        node = adapter()
        node.rs485_ready = True
        node.last_modbus_write = 0.0
        node.modbus_write_period_s = 0.0
        node.confirmed_at, node.ramp_wait_s = 0.0, 0.087
        node.gear_ratio = 1.0
        node.max_motor_rpm = 700.0
        node.left_motor_id = 1
        node.right_motor_id = 2
        node.rpm_scale = 1.0
        node.rpm_register = 0x001D
        node.command_register = 0x0027
        node.velocity_start_value = 2
        node.last_sent_left_rpm = None
        node.last_sent_right_rpm = None
        node._handle_drive_write_failure = lambda stage: self.fail(stage)
        calls = []
        node._write_register = lambda motor, address, value: (
            calls.append((motor, address, value)) or True)
        stop_calls = []
        node._stop_both_motors = lambda force=False: (
            stop_calls.append(force) or True)
        node._command_timed_out = lambda: True
        command = type('Command', (), {
            'rpm_left': 10.0, 'rpm_right': 20.0})()

        self.assertFalse(node._send_rs485_velocity(command))
        self.assertEqual(
            [(motor, address) for motor, address, _ in calls],
            [(1, 0x001D), (2, 0x001D)],
        )
        self.assertEqual(stop_calls, [True])

        source = method_source('_send_rs485_velocity')
        second_setpoint = source.index(
            'self._write_motor_setpoint(self.right_motor_id, right_rpm)')
        timeout_check = source.index('self._command_timed_out()', second_setpoint)
        self.assertLess(timeout_check, source.index(
            'self._write_motor_start(self.left_motor_id)'))

    def test_command_expiring_between_motor_starts_stops_both(self):
        adapter = method_class(
            '_send_rs485_velocity', '_write_motor_setpoint',
            '_write_motor_start', '_quantize_motor_rpm', '_clamp')
        node = adapter()
        node.rs485_ready = True
        node.started = set()
        node.last_modbus_write = 0.0
        node.modbus_write_period_s = 0.0
        node.confirmed_at, node.ramp_wait_s = 0.0, 0.087
        node.gear_ratio = 1.0
        node.max_motor_rpm = 700.0
        node.left_motor_id = 1
        node.right_motor_id = 2
        node.rpm_scale = 1.0
        node.rpm_register = 0x001D
        node.command_register = 0x0027
        node.velocity_start_value = 2
        node.last_sent_left_rpm = None
        node.last_sent_right_rpm = None
        node._handle_drive_write_failure = lambda stage: self.fail(stage)
        calls = []
        node._write_register = lambda motor, address, value: (
            calls.append((motor, address, value)) or True)
        stop_calls = []
        node._stop_both_motors = lambda force=False: (
            stop_calls.append(force) or True)
        timeout_results = iter((False, True))
        node._command_timed_out = lambda: next(timeout_results)
        command = type('Command', (), {
            'rpm_left': 10.0, 'rpm_right': 20.0})()

        self.assertFalse(node._send_rs485_velocity(command))
        self.assertEqual(
            [(motor, address) for motor, address, _ in calls],
            [(1, 0x001D), (2, 0x001D), (1, 0x0027)],
        )
        self.assertEqual(stop_calls, [True])

        source = method_source('_send_rs485_velocity')
        left_start = source.index('self._write_motor_start(self.left_motor_id)')
        timeout_check = source.index('self._command_timed_out()', left_start)
        self.assertLess(timeout_check, source.index(
            'self._write_motor_start(self.right_motor_id)'))

    def test_partial_client_is_closed_when_connect_raises(self):
        adapter = method_class('_connect_modbus')

        class ExplodingClient:
            instances = []

            def __init__(self, **_kwargs):
                self.closed = False
                self.__class__.instances.append(self)

            def connect(self):
                raise RuntimeError('serial open failed')

            def close(self):
                self.closed = True

        adapter._connect_modbus.__globals__['ModbusSerialClient'] = ExplodingClient
        node = adapter()
        node.modbus_client = None
        node.rs485_port = '/dev/test'
        node.baudrate = 115200
        node.modbus_timeout_s = 0.1
        node.modbus_retries = 0
        node._prepare_encoder_reconnect = lambda: None
        faults = []
        node._mark_bus_fault = faults.append
        node.get_logger = lambda: Logger()

        node._connect_modbus()
        self.assertEqual(len(ExplodingClient.instances), 1)
        self.assertTrue(ExplodingClient.instances[0].closed)
        self.assertEqual(faults, ['rs485_connect_exception'])

    def test_semantic_encoder_config_fault_is_latched_without_reconnect(self):
        adapter = method_class('_latch_encoder_config_fault')

        class ClosableClient:
            def __init__(self):
                self.closed = False

            def close(self):
                self.closed = True

        node = adapter()
        client = ClosableClient()
        node.modbus_client = client
        node.rs485_ready = True
        node.encoder_config_fault_latched = False
        encoder_failures = []
        stops = []
        bus_faults = []
        node._encoder_failure = encoder_failures.append
        node._stop_both_motors = lambda force=False: stops.append(force) or True
        node._mark_bus_fault = bus_faults.append
        node.get_logger = lambda: Logger()

        reason = 'segmentierung_abweichend_von_abnahme'
        node._latch_encoder_config_fault(reason)
        self.assertTrue(node.encoder_config_fault_latched)
        self.assertEqual(encoder_failures, [reason])
        self.assertEqual(stops, [True])
        self.assertEqual(bus_faults, [reason])
        self.assertTrue(client.closed)
        self.assertIsNone(node.modbus_client)
        ensure_source = method_source('_ensure_rs485')
        self.assertLess(
            ensure_source.index('self.encoder_config_fault_latched'),
            ensure_source.index('self._connect_modbus()'),
        )

    def test_watchdog_rechecks_age_after_blocking_bus_work(self):
        adapter = method_class('_command_timed_out')
        clock = type('MonotonicClock', (), {'value': 10.24})()
        adapter._command_timed_out.__globals__['time'] = type(
            'FakeTime', (), {'monotonic': staticmethod(lambda: clock.value)})
        node = adapter()
        node.last_cmd_monotonic = 10.0
        node.cmd_timeout = 0.25
        self.assertFalse(node._command_timed_out())
        clock.value = 10.251
        self.assertTrue(node._command_timed_out())

        update_source = method_source('_update')
        first = update_source.index('self._command_timed_out()')
        second = update_source.index('self._command_timed_out()', first + 1)
        self.assertGreater(second, update_source.index('self._poll_encoder_feedback('))
        for how in ('velocity', 'steps'):
            self.assertLess(second, update_source.index(f'self._send_rs485_{how}(self.active_wheel_cmd)'))

    def test_manifest_declares_direct_rcl_interfaces_dependency(self):
        manifest = (PACKAGE_ROOT / 'package.xml').read_text(encoding='utf-8')
        self.assertIn('<depend>rcl_interfaces</depend>', manifest)

    def test_verified_ramp_configuration_is_fail_closed(self):
        config = CONFIG_PATH.read_text(encoding='utf-8')
        # Nicht 100: Den Wert haben die Motoren nach dem Einschalten, und _notice_power_loss saehe keinen Unterschied.
        self.assertIn('accel_ms: 99', config)
        self.assertIn('decel_ms: 99', config)
        self.assertIn('start_speed_rpm: 5', config)
        # Der Motor muss eine Rampe beenden, bevor der naechste Sollwert kommt.
        self.assertIn('modbus_write_period_s: 0.10', config)

        ramp_source = method_source('_write_ramps')
        self.assertIn(
            'self._write_register(motor_id, register, value)', ramp_source)
        self.assertIn('return False', ramp_source)
        connect_source = method_source('_connect_modbus')
        self.assertIn('if not self._write_ramps():', connect_source)
        self.assertIn(
            "self._mark_bus_fault('rampen_nicht_bestaetigt')", connect_source)

    def test_standing_still_fills_no_screen(self):
        """Eine Zeile je Sekunde im Stand verdeckte die Meldungen, nach denen die Anleitung fragt (26.12.2026)."""

        said, wheels = [], SimpleNamespace(rpm_left=0.0, rpm_right=0.0)
        node = method_class('_throttled_log')()
        node.last_log_time, node.last_log_moving, node.active_wheel_cmd = 0.0, True, wheels
        node.cmd_v, node.cmd_w, node.gear_ratio = 0.0, 0.0, 10.0
        node.get_logger = lambda: SimpleNamespace(info=said.append)

        def seconds(count):
            before = len(said)
            for _ in range(count):
                node.last_log_time -= 1.1
                node._throttled_log(False)
            return len(said) - before

        self.assertEqual(seconds(5), 1)
        wheels.rpm_left = -3.0
        self.assertEqual(seconds(5), 5)
        wheels.rpm_left = 0.0
        self.assertEqual(seconds(5), 1)         # dass er steht, sagt er noch

    def power_node(self):
        """Node ohne ROS, in dessen Motoren unsere Werte stehen."""
        node = method_class(
            '_settings', '_settings_kept', '_notice_power_loss', '_write_ramps', '_on_cmd_vel', '_poll_encoder_feedback',
            '_forget_command', '_motor_does_not_follow')()
        node.left_motor_id, node.right_motor_id = 1, 2
        node.accel_register, node.decel_register, node.start_speed_register = 0x1E, 0x1F, 0x20
        node.accel_ms, node.decel_ms, node.start_speed_rpm = 99, 99, 5
        node.motors = {(motor, register): value for motor in (1, 2)
                       for register, value in ((0x1E, 99), (0x1F, 99), (0x20, 5))}
        node._read_register = lambda motor, register: node.motors[motor, register]
        node.motors_on_since, node.wait_for_zero, node.loss_noticed = None, False, False
        node.motor_fault = node.motor_fault_since = None
        node.cmd_v = node.cmd_w = 0.1
        node.max_linear = node.max_angular = 1.0
        node._clamp = lambda value, low, high: max(low, min(high, value))
        node._twist_to_wheels = lambda v, w: (v, w)
        node.active_wheel_cmd = (0.1, 0.1)
        node.get_clock = lambda: type('Clock', (), {'now': lambda _self: None})()
        node.get_logger = lambda: Logger()
        return node

    @staticmethod
    def command(v, w=0.0):
        return type('Message', (), {
            'linear': type('Linear', (), {'x': v})(), 'angular': type('Angular', (), {'z': w})()})()

    def test_without_power_the_motors_forget_and_the_robot_waits_for_a_zero_command(self):
        # 100, 100, 30: so lasen sich die Motoren von Amadeus. Jeder Wert fuer sich verraet es, auch an nur einem Motor.
        for motor, register, value in ((1, 0x1E, 100), (2, 0x1F, 100), (2, 0x20, 30)):
            with self.subTest(motor=motor, register=register):
                node = self.power_node()
                node.motors[motor, register] = value
                self.assertTrue(node._notice_power_loss())
                self.assertIsNotNone(node.motors_on_since)
                self.assertEqual((node.cmd_v, node.cmd_w, node.active_wheel_cmd.rpm_left), (0.0, 0.0, 0.0))
                node._on_cmd_vel(self.command(0.1))         # das Steuerkreuz ist noch gedrueckt, der Auftrag laeuft noch
                self.assertEqual((node.cmd_v, node.active_wheel_cmd), (0.0, (0.0, 0.0)))
                node._on_cmd_vel(self.command(0.0))
                node._on_cmd_vel(self.command(0.1))
                self.assertEqual((node.cmd_v, node.active_wheel_cmd), (0.1, (0.1, 0.0)))

    def test_when_one_motor_does_not_turn_both_stop_and_wait_for_a_zero_command(self):
        node, stops, faults = self.power_node(), [], []
        node._stop_both_motors = lambda force: stops.append(force) or True
        node._mark_bus_fault = faults.append
        node._motor_does_not_follow('left')
        since = node.motor_fault_since
        self.assertEqual((stops, faults, node.motor_fault, node.cmd_v), ([True], [], 'left', 0.0))
        node._on_cmd_vel(self.command(0.1))                 # der Auftrag weiss es noch nicht
        self.assertEqual(node.cmd_v, 0.0)
        node._on_cmd_vel(self.command(0.0))
        node._on_cmd_vel(self.command(0.1))                 # der naechste Auftrag versucht es wieder
        self.assertEqual(node.cmd_v, 0.1)
        node._motor_does_not_follow('left')
        self.assertGreater(node.motor_fault_since, since)
        node.motors[1, 0x20] = 30                           # aus- und eingeschaltet, das loescht den Alarm
        self.assertTrue(node._notice_power_loss())
        self.assertIsNone(node.motor_fault)

    def test_motors_that_lost_their_power_too_briefly_for_a_missing_answer_are_not_called_defective(self):
        node, faults = self.power_node(), []
        node._stop_both_motors, node._mark_bus_fault = lambda force: True, faults.append
        node.motors[1, 0x20] = node.motors[2, 0x20] = 30
        node._motor_does_not_follow('both')
        self.assertEqual((faults, node.motor_fault), (['motoren_waren_stromlos'], None))

    def test_a_motor_that_cannot_be_asked_any_more_counts_as_defective(self):
        node = self.power_node()
        node._stop_both_motors = lambda force: False
        node.motors[1, 0x20] = None
        node._motor_does_not_follow('left')
        self.assertEqual((node.motor_fault, node.cmd_v), ('left', 0.0))

    def test_as_long_as_our_values_do_not_get_in_it_is_the_same_loss_of_power(self):
        """Beim zweiten Verbinden zaehlte derselbe Stromausfall noch einmal und beendete eine Fahrt, die inzwischen lief."""
        node = self.power_node()
        node.rs485_ready = True
        node.motors[2, 0x20] = 30
        answers = [False] + 20 * [True]                     # die erste Antwort auf dem Bus geht verloren
        node._write_register = lambda motor, register, value: answers.pop(0) and not node.motors.update({(motor, register): value})
        self.assertTrue(node._notice_power_loss())
        since = node.motors_on_since
        self.assertFalse(node._write_ramps())
        node._on_cmd_vel(self.command(0.0))
        node._on_cmd_vel(self.command(0.1))
        self.assertTrue(node._notice_power_loss())          # zwei Sekunden spaeter, neu verbunden
        self.assertEqual((node.motors_on_since, node.wait_for_zero, node.cmd_v), (since, False, 0.1))
        self.assertTrue(node._write_ramps())
        node.motors[1, 0x1E] = 100                          # jetzt ist es ein neuer
        self.assertTrue(node._notice_power_loss())
        self.assertGreater(node.motors_on_since, since)
        self.assertTrue(node.wait_for_zero)

    def test_a_pulled_usb_cable_changes_nothing_in_the_motors_and_heals_by_itself(self):
        node = self.power_node()
        self.assertTrue(node._notice_power_loss())
        self.assertIsNone(node.motors_on_since)
        node._on_cmd_vel(self.command(0.1))
        self.assertEqual(node.cmd_v, 0.1)

    def test_nothing_is_written_before_it_is_known_whether_the_motors_had_power(self):
        node = self.power_node()
        node.motors[2, 0x1F] = None                         # antwortet nicht
        node.motors[1, 0x20] = 30
        self.assertFalse(node._notice_power_loss())
        self.assertIsNone(node.motors_on_since)
        source = method_source('_connect_modbus')
        self.assertLess(source.index('if not self._stop_both_motors(force=True):'),
                        source.index('if not self._notice_power_loss():'))
        self.assertLess(source.index("self._mark_bus_fault('rampen_nicht_lesbar')"),
                        source.index('if not self._write_ramps():'))

    def test_a_short_loss_of_power_is_noticed_without_a_new_connection(self):
        for start_speed, failures, fault, accepted in (
                (5, 0, [], 1), (5, 2, [], 1), (30, 2, ['motoren_waren_stromlos'], 0), (None, 2, [], 0)):
            with self.subTest(start_speed=start_speed, failures=failures):
                node = self.power_node()
                node.motors[2, 0x20] = start_speed
                node.rs485_ready, node.encoder_tracker = True, object()
                node.encoder_last_poll, node.encoder_feedback_period_s = 0.0, 0.0
                node.encoder_consecutive_failures, node.encoder_feedback_ok = failures, True
                node._read_encoder_pair = lambda: ('links', 'rechts')
                faults, failed, pairs = [], [], []
                node._mark_bus_fault, node._encoder_failure = faults.append, failed.append
                node._accept_encoder_pair = lambda pair, at, took_s: pairs.append(pair)
                node._poll_encoder_feedback()
                self.assertEqual((faults, len(pairs)), (fault, accepted))
                self.assertEqual(failed, ['rampen_nicht_lesbar'] if start_speed is None else [])

    def test_a_motor_that_perhaps_still_turns_is_told_to_stop_again_soon(self):
        node = method_class('_ensure_rs485')()
        node.encoder_config_fault_latched, node.rs485_ready, node.get_logger = False, False, lambda: Logger()
        node.reconnect_period_s, node.urgent_period_s, node.urgent_for_s = 2.0, 0.3, 10.0
        for cannot_stop, since, last_try, tries in (
                ('left', 100.0, 101.0, 0), ('left', 100.0, 100.9, 1),           # alle 0,3 s
                ('left', 90.0, 100.5, 0), ('left', 90.0, 99.0, 1),              # nach 10 s wieder alle 2 s
                (None, None, 100.5, 0), (None, None, 99.0, 1)):                 # es dreht sich keiner
            with self.subTest(cannot_stop=cannot_stop, since=since, last_try=last_try):
                node.cannot_stop, node.cannot_stop_since, node.last_reconnect_try, node.tried = cannot_stop, since, last_try, 0

                def connect():
                    node.tried += 1
                node._connect_modbus = connect
                node._ensure_rs485.__globals__['time'] = type('Clock', (), {'monotonic': staticmethod(lambda: 101.25)})
                node._ensure_rs485()
                self.assertEqual(node.tried, tries)

    def test_the_way_of_a_gap_counts_only_if_the_motors_had_power_all_the_time(self):
        class Client:
            def __init__(self, **_settings):
                pass

            def connect(self):
                return True

            def close(self):
                pass

        for lost_power, resets, caught_up in ((False, 0, 1), (True, 1, 0)):
            with self.subTest(lost_power=lost_power):
                node = method_class('_connect_modbus')()
                node._connect_modbus.__globals__['ModbusSerialClient'] = Client
                node.encoder_tracker, node.loss_noticed, node.modbus_client = Tracker(), False, None
                node.rs485_port, node.baudrate, node.modbus_timeout_s, node.modbus_retries = 'port', 115200, 0.1, 0
                node.get_logger, node.odometry_source = (lambda: Logger()), 'encoder_position'
                node._prepare_encoder_reconnect, node._hurry_the_adapter = (lambda: None), (lambda client: None)
                node._stop_both_motors = lambda force: True

                def notice(node=node, lost_power=lost_power):
                    node.loss_noticed = lost_power
                    return True

                def initialize(node=node):
                    node.known = (node.encoder_tracker.reset_calls, node.encoder_tracker.catch_up_calls)
                    return True
                node._notice_power_loss, node._write_ramps, node._initialize_encoder_feedback = notice, (lambda: True), initialize
                node._connect_modbus()
                self.assertEqual(node.known, (resets, caught_up))               # und das vor der ersten neuen Probe

    def test_the_way_goes_on_after_a_crash_but_not_after_a_new_start_of_the_software(self):
        """Der neue Treiber begann bei null, und fuer die Ortung sprang der Roboter dorthin (Simulation, 26.12.2026)."""
        with tempfile.TemporaryDirectory() as folder:
            def driver(run):
                node = method_class('_resume_odometry', '_remember_odometry')()
                node.this_run, node.odometry_file, node.get_logger = run, Path(folder) / 'way', lambda: Logger()
                node.encoder_tracker = EncoderOdometry(         # ein Zaehlschritt ist ein Zentimeter
                    wheel_radius_m=1.0 / (2.0 * math.pi), wheel_separation_m=0.5, gear_ratio=1.0,
                    counts_per_motor_revolution=100.0, max_motor_rpm=6000.0)
                node.x = node.y = node.yaw = 0.0
                node._resume_odometry()
                return node

            first = driver(['boot', 1])
            first._remember_odometry()                              # noch keine Antwort der Motoren: nichts zu merken
            self.assertEqual(os.listdir(folder), [])
            first.encoder_tracker.update(100, 100, 3.0)
            first.encoder_tracker.update(120, 120, 4.0)
            first._remember_odometry()
            second = driver(['boot', 1])
            self.assertAlmostEqual(second.x, 0.2)
            self.assertTrue(second.encoder_tracker.update(130, 130, 4.5).accepted)
            self.assertAlmostEqual(second.encoder_tracker.x_m, 0.3)
            for other in (['boot', 2], ['another boot', 1]):
                self.assertEqual(driver(other).x, 0.0)
            for broken in ('', '{}', '[]', '{"run": ["boot", 1]}', (Path(folder) / 'way').read_text()[:-20]):
                (Path(folder) / 'way').write_text(broken)
                self.assertEqual(driver(['boot', 1]).x, 0.0)

    def test_the_guard_of_the_motors_is_there_before_the_first_command_and_hears_from_every_round(self):
        source = NODE_PATH.read_text(encoding='utf-8')
        start = source.index('self.motor_guard = MotorGuard(')
        self.assertLess(source.index('elif not self.dry_run and self.allow_rs485:'), start)     # im Trockenlauf keiner
        self.assertLess(start, source.index('self._connect_modbus()', start))
        self.assertEqual(method_source('_update').splitlines()[1].strip(), 'self._sign_of_life()')
        self.assertLess(source.index('self.started = left_turning('), start)                    # vorher: Er ueberschreibt die Notiz

    def test_the_guard_knows_which_motors_turn_before_they_do_and_hears_from_every_request(self):
        """An einem stummen Bus dauert ein Durchgang bis zu 14 Antwortfristen. Mit einem Zeichen je Durchgang musste der Waechter 2,3 s
        warten, und so lange rollte ein Roboter mit haengendem Treiber: 24 cm bei 0,10 m/s (Simulation, 26.12.2026)."""
        node = method_class('_write_motor_start', '_write_motor_stop', '_write_register', '_read_registers',
                            '_note_modbus_read_failure', '_mark_bus_fault')()
        happened, silent = [], []

        class Client:
            def write_register(self, _address, value, device_id):
                happened.append((value, device_id))
                return type('Answer', (), {'isError': lambda _self: device_id in silent})()

            def read_holding_registers(self, _address, count, device_id):
                happened.append('read')
                return type('Answer', (), {'isError': lambda _self: False, 'registers': [0] * count})()

        node.modbus_client, node.started, node.command_register = Client(), set(), 0x27
        node.velocity_start_value, node.stop_value = 'start', 'stop'
        node.motor_guard = type('Guard', (), {'alive': staticmethod(lambda turning: happened.append(set(turning)))})()
        self.assertTrue(node._write_motor_start(1))
        self.assertEqual(happened, [{1}, ('start', 1)])
        happened.clear()
        self.assertTrue(node._write_motor_stop(1))
        self.assertEqual(happened, [{1}, ('stop', 1), set()])
        happened.clear()
        node._read_registers(2, 0x100, 2)
        self.assertEqual(happened, [set(), 'read'])
        silent.append(2)
        node._write_motor_start(2)
        self.assertFalse(node._write_motor_stop(2))
        self.assertEqual(node.started, {2})                     # auch eine verlorene Antwort: er dreht sich womoeglich

    def test_a_motor_left_turning_by_the_driver_before_is_reported_even_if_the_port_is_gone(self):
        """Der neue meldete, dass sich nichts dreht, und das Rad drehte weiter (gemessen von der PMU-Sitzung, 26.12.2026)."""
        class NoPort:
            def __init__(self, **_settings):
                pass

            def connect(self):
                return False

            def close(self):
                pass

        class Refuses(NoPort):
            def connect(self):
                raise OSError('kein Anschluss')

        for client in (NoPort, Refuses):
            for left_open, reported in ((set(), None), ({1}, 'left'), ({1, 2}, 'both')):
                with self.subTest(client=client.__name__, left_open=left_open):
                    node = method_class('_connect_modbus')()
                    node._connect_modbus.__globals__['ModbusSerialClient'] = client
                    node.modbus_client, node.rs485_port, node.baudrate = None, 'port', 115200
                    node.modbus_timeout_s, node.modbus_retries = 0.05, 0
                    node.get_logger, node._prepare_encoder_reconnect = (lambda: Logger()), (lambda: None)
                    node._mark_bus_fault, node.cannot_stop, node.cannot_stop_since = (lambda reason: None), None, None
                    node.started = left_open
                    node._connect_modbus()
                    self.assertEqual(node.cannot_stop, reported)
                    self.assertEqual(node.cannot_stop_since is None, reported is None)

    def test_the_way_is_kept_in_memory_and_every_port_has_its_own(self):
        """Mehrmals je Sekunde geschrieben: nicht auf die SSD. Ohne XDG_RUNTIME_DIR, also als Systemdienst, nach /dev/shm."""
        file, before = method_class('memory_file').memory_file, os.environ.pop('XDG_RUNTIME_DIR', None)
        try:
            self.assertEqual(file('odometry', '/dev/homemy_drive'), Path(f'/dev/shm/homemy_odometry_{os.getuid()}_dev_homemy_drive'))
            self.assertNotEqual(file('stop', '/dev/homemy_drive'), file('odometry', '/dev/homemy_drive'))
            self.assertNotEqual(file('stop', '/dev/homemy_drive'), file('stop', '/tmp/homemy_sim_drive_1'))
            with tempfile.TemporaryDirectory() as folder:
                os.environ['XDG_RUNTIME_DIR'] = folder
                self.assertEqual(file('stop', '/dev/homemy_drive').parent, Path(folder))
        finally:
            os.environ.pop('XDG_RUNTIME_DIR', None)
            if before is not None:
                os.environ['XDG_RUNTIME_DIR'] = before

    def test_the_usb_adapter_is_told_to_hurry_before_anything_else_and_may_refuse(self):
        """Ein FTDI-Chip sammelt Antworten sonst bis zu 16 ms lang."""
        for refuses in (None, ValueError, OSError):
            with self.subTest(refuses=refuses):
                told = []

                def tell(on, told=told, refuses=refuses):
                    told.append(on)
                    if refuses is not None:
                        raise refuses('unbekannt')
                node = method_class('_hurry_the_adapter')()
                node.get_logger = lambda: Logger()
                node._hurry_the_adapter(type('Client', (), {'socket': type('Port', (), {'set_low_latency_mode': staticmethod(tell)})})())
                self.assertEqual(told, [True])
                node._hurry_the_adapter(object())           # ohne Anschluss, wie in anderen Fassungen von pymodbus
        source = method_source('_connect_modbus')
        self.assertLess(source.index('self._hurry_the_adapter(client)'), source.index('self._stop_both_motors(force=True)'))

    def test_without_encoders_it_says_that_it_stands_but_not_before_they_have_ever_spoken(self):
        node = method_class('_odometry_is_missing')()
        node._odometry_is_missing.__globals__['time'] = type('Clock', (), {'monotonic': staticmethod(lambda: 100.0)})
        for published_at, missing in ((None, False), (99.9, False), (99.6, True), (10.0, True)):
            node.odom_published_at = published_at
            self.assertEqual(node._odometry_is_missing(), missing)
        source = method_source('_update')
        self.assertLess(source.index('if publish_odom:'), source.index('elif self._odometry_is_missing():'))

    def test_a_new_client_knows_nothing_of_what_the_last_one_measured(self):
        adapter = method_class('_prepare_encoder_reconnect')
        node = adapter()
        node.encoder_tracker, node.follow_watch = Tracker(), Watch()
        node.encoder_connection_initialized = True
        node.encoder_feedback_ok = True
        node.encoder_last_success = 1.0
        node.encoder_last_update = object()
        node.encoder_last_failure_reason = ''
        node.encoder_left_high_word_first = True
        node.encoder_right_high_word_first = True
        node.meas_v = 0.1
        node.meas_w = 0.0
        node.feedback_ok = True

        node._prepare_encoder_reconnect()
        self.assertEqual(node.follow_watch.forgot, 1)
        self.assertFalse(node.encoder_connection_initialized)
        self.assertIsNone(node.encoder_last_success)
        self.assertIsNone(node.encoder_left_high_word_first)
        self.assertIsNone(node.meas_v)

    def test_encoder_init_returns_feedback_status_not_old_baseline(self):
        source = method_source('_initialize_encoder_feedback')
        self.assertIn('return self.encoder_connection_initialized', source)
        self.assertNotIn('return self.encoder_tracker.initialized', source)

    def test_zero_command_is_routed_to_stop_not_start(self):
        source = method_source('_update')
        self.assertIn('motion_requested', source)
        self.assertLess(
            source.index('not motion_requested'),
            source.index('self._send_rs485_velocity(self.active_wheel_cmd)'),
        )

    def test_repeated_read_errors_escalate_at_configured_threshold(self):
        adapter = method_class('_note_modbus_read_failure')
        node = adapter()
        node.modbus_read_failures = 0
        node.encoder_failure_stop_count = 3
        escalated = []
        node._handle_bus_read_failure = escalated.append

        node._note_modbus_read_failure('read')
        node._note_modbus_read_failure('read')
        self.assertEqual(escalated, [])
        node._note_modbus_read_failure('read')
        self.assertEqual(escalated, ['read'])

    def test_read_transport_fault_attempts_stop_before_reconnect(self):
        source = method_source('_handle_bus_read_failure')
        self.assertIn('self._stop_both_motors(force=True)', source)
        self.assertLess(
            source.index('self._stop_both_motors(force=True)'),
            source.index('self._mark_bus_fault(reason)'),
        )

    def test_encoder_odom_is_only_published_for_new_measurement(self):
        source = method_source('_update')
        self.assertIn('publish_odom = self.encoder_new_measurement', source)
        self.assertIn('self.encoder_new_measurement = False', source)
        self.assertIn('if publish_odom:', source)

    def test_odom_covariance_is_not_falsely_perfect(self):
        source = method_source('_publish_odom')
        self.assertIn('msg.pose.covariance[0]', source)
        self.assertIn('msg.pose.covariance[35]', source)
        self.assertIn('msg.twist.covariance[0]', source)
        self.assertIn('msg.twist.covariance[35]', source)

    def test_primitive_read_does_not_reset_pair_failure_counter(self):
        source = method_source('_read_registers')
        self.assertNotIn('self.modbus_read_failures = 0', source)
        encoder_source = method_source('_poll_encoder_feedback')
        speed_source = method_source('_poll_speed_feedback')
        self.assertIn('self.modbus_read_failures = 0', encoder_source)
        self.assertIn('self.modbus_read_failures = 0', speed_source)

    def test_speed_rollback_is_fail_closed_on_missing_pair(self):
        source = method_source('_update')
        self.assertIn('motion_allowed = self.feedback_ok', source)

    def test_nonfinite_command_is_fail_closed(self):
        source = method_source('_on_cmd_vel')
        self.assertIn('math.isfinite(raw_v)', source)
        self.assertIn('math.isfinite(raw_w)', source)
        self.assertIn('self.active_wheel_cmd = WheelCommand()', source)
        self.assertIn('self.invalid_cmd_count += 1', source)

    def test_motor_deadband_uses_quantized_register_values(self):
        source = method_source('_update')
        self.assertIn('self._quantize_motor_rpm(', source)
        self.assertNotIn('math.isclose(', source)

    def test_watchdog_uses_monotonic_time_and_latest_only_qos(self):
        source = method_source('_update')
        self.assertIn('self._command_timed_out()', source)
        watchdog_source = method_source('_command_timed_out')
        self.assertIn('time.monotonic() - self.last_cmd_monotonic', watchdog_source)
        self.assertLess(source.index('self._send_stop_if_needed()'),
                        source.index('if dt <= 0.0:'))
        validation = method_source('_validate_parameters')
        self.assertIn('self.use_sim_time', validation)
        constructor = method_source('__init__')
        subscription = constructor.split('self.cmd_sub = self.create_subscription', 1)[1]
        self.assertIn('self._on_cmd_vel, 1)', subscription)

    def test_the_watchdog_is_called_whatever_the_clock_of_the_computer_does(self):
        """Der Zeitgeber richtete sich nach der Rechneruhr: Als sie um 5 s zurueckgestellt wurde, rief 5 s lang niemand den
        Watchdog auf, und der Roboter rollte ohne Fahrbefehl 1,03 m weiter statt 0,07 m (Simulation, 24.12.2026)."""
        timer = method_source('__init__').split('self.timer = self.create_timer(', 1)[1].split('\n', 1)[0]
        self.assertIn('self._update', timer)
        self.assertIn('clock=Clock(clock_type=ClockType.STEADY_TIME)', timer)

    def test_runtime_sim_time_switch_is_rejected_when_motors_are_live(self):
        source = method_source('_guard_runtime_parameters')
        self.assertIn("parameter.name == 'use_sim_time'", source)
        self.assertIn('successful=False', source)
        constructor = method_source('__init__')
        self.assertIn('add_on_set_parameters_callback', constructor)

    def test_zero_command_stop_precedes_feedback_reads(self):
        source = method_source('_update')
        self.assertLess(
            source.index('if not motion_requested:'),
            source.index('self._poll_encoder_feedback('),
        )

    def test_nonfinite_command_runtime_stops_for_all_nonfinite_inputs(self):
        adapter = method_class('_on_cmd_vel')
        for raw_v, raw_w in (
                (math.nan, 0.0), (math.inf, 0.0), (-math.inf, 0.0),
                (0.0, math.nan), (0.0, math.inf), (0.0, -math.inf)):
            with self.subTest(raw_v=raw_v, raw_w=raw_w):
                node = adapter()
                node.invalid_cmd_count = 0
                node.cmd_v = 1.0
                node.cmd_w = 1.0
                node.get_clock = lambda: type(
                    'Clock', (), {'now': lambda _self: object()})()
                node.get_logger = lambda: Logger()
                message = type('Message', (), {
                    'linear': type('Linear', (), {'x': raw_v})(),
                    'angular': type('Angular', (), {'z': raw_w})(),
                })()
                node._on_cmd_vel(message)
                self.assertEqual(node.invalid_cmd_count, 1)
                self.assertEqual(node.cmd_v, 0.0)
                self.assertEqual(node.cmd_w, 0.0)
                self.assertEqual(node.active_wheel_cmd.rpm_left, 0.0)
                self.assertEqual(node.active_wheel_cmd.rpm_right, 0.0)

    def test_quantized_sub_rpm_command_is_zero(self):
        adapter = method_class('_quantize_motor_rpm', '_clamp')
        node = adapter()
        node.rpm_scale = 1.0
        self.assertEqual(node._quantize_motor_rpm(0.49), 0)
        self.assertEqual(node._quantize_motor_rpm(-0.49), 0)
        self.assertEqual(node._quantize_motor_rpm(0.51), 1)
        self.assertEqual(node._quantize_motor_rpm(-0.51), -1)

    def test_unknown_counts_fail_closed(self):
        source = NODE_PATH.read_text(encoding='utf-8')
        self.assertIn('encoder_counts_per_motor_revolution <= 0.0', source)
        self.assertIn('retries=self.modbus_retries', source)
        self.assertIn('self.encoder_expected_segment <= 0', source)
        self.assertIn('self.encoder_expected_resolution <= 0', source)
        self.assertIn('Zuerst ess23_readonly_check ausfuehren', source)
        config = CONFIG_PATH.read_text(encoding='utf-8')
        self.assertIn('odometry_source: "encoder_position"', config)
        # HomeMy: Die Werte sind am HomeMy-Motorpaar noch nicht gemessen (H2).
        # Die Nullen verriegeln den echten Encoderpfad, bis H2 bestanden ist.
        # Wer hier Werte eintraegt, muss H2 an HomeMy gefahren haben.
        self.assertIn('encoder_counts_per_motor_revolution: 0.0', config)
        self.assertIn('encoder_expected_segment: 0', config)
        self.assertIn('encoder_expected_resolution: 0', config)
        self.assertIn('dry_run: true', config)
        self.assertIn('allow_rs485: false', config)

    def test_diagnostic_contract_is_visible(self):
        source = method_source('_publish_state')
        for field in (
                'odometry_source', 'encoder_feedback_ok', 'encoder_stale',
                'encoder_position_left_u32', 'encoder_position_right_u32',
                'encoder_delta_left', 'encoder_delta_right',
                'encoder_consecutive_failures', 'encoder_rejected_updates',
                'ready', 'motors_on_since'):            # diese beiden liest die Bewegungsfreigabe
            self.assertIn(repr(field), source)


if __name__ == '__main__':
    unittest.main(verbosity=2)
