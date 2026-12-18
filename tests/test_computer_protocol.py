"""Current mechanical ingress rejects obsolete/ambiguous data before dispatch."""
import json
import struct
import unittest

from jsonschema import Draft202012Validator

from harness.computer.protocol import (
    ControlError, action_schema, decode_json, encode_packet, source, state, validate_actions,
    validate_input, wire_header,
)


class ComputerProtocolTests(unittest.TestCase):
    def test_stream_packet_retains_raw_png_without_base64(self):
        png = b'\x89PNG\r\n\x1a\n' + bytes(range(256))
        packet = encode_packet('receipt', {'id': 'a' * 32}, png)
        size = struct.unpack('!I', packet[:4])[0]
        header = wire_header(decode_json(packet[4:4 + size]))
        self.assertEqual(header['payload_bytes'], len(png))
        self.assertEqual(packet[4 + size:], png)
        self.assertEqual(header['schema'], 'computer-wire/1')

    def test_no_image_or_unbounded_body_can_enter_native_request(self):
        for kind, count in [('request', 1), ('state', 1), ('receipt', 67108865)]:
            with self.subTest(kind=kind, count=count), self.assertRaises(ControlError):
                wire_header({'schema': 'computer-wire/1', 'kind': kind,
                             'value': {}, 'payload_bytes': count})
        with self.assertRaises(ControlError):
            wire_header({'schema': 'computer-wire/0', 'kind': 'request',
                         'value': {}, 'payload_bytes': 0})

    def test_json_ingress_rejects_duplicate_keys_nonfinite_and_oversize(self):
        for text in ('{"id":1,"id":2}', '{"remaining":NaN}', '{"x":Infinity}'):
            with self.subTest(text=text), self.assertRaises(ControlError):
                decode_json(text)
        with self.assertRaises(ControlError):
            decode_json('"' + 'x' * 64 + '"', maximum=64)

    def test_obsolete_target_version_cannot_be_current_authority(self):
        old = {'schema': 'computer-target/1', 'session': 'a' * 32, 'pid': 1,
               'window_id': 1, 'paused': False, 'takeover_generation': 0,
               'latest_frame': None, 'error': ''}
        with self.assertRaises(ControlError):
            state(old, session='a' * 32, pid=1)
        old['schema'] = 'computer-target/2'
        self.assertEqual(state(old, session='a' * 32, pid=1), old)

    def test_keys_need_no_informing_image_but_public_click_cannot_supply_geometry(self):
        self.assertEqual(validate_actions([{'type': 'key', 'key': 'ESC', 'modifiers': []}]),
                         [{'type': 'key', 'key': 'ESC', 'modifiers': []}])
        self.assertEqual(validate_actions([{'type': 'click', 'x': 0, 'y': 1, 'button': 'left'}])[0]['x'], 0)
        with self.assertRaises(ControlError):
            validate_actions([{'type': 'click', 'x': 0, 'y': 1, 'button': 'left', 'geometry': {}}])
        self.assertEqual(len(validate_actions([{'type': 'wait', 'seconds': 2}] * 6)), 6)
        with self.assertRaises(ControlError):
            validate_actions([{'type': 'wait', 'seconds': 2}] * 6 + [{'type': 'wait', 'seconds': 0.5}])
        with self.assertRaises(ControlError):
            validate_actions([{'type': 'wait', 'seconds': 2}] * 8)

    def test_key_schema_and_runtime_accept_the_same_basic_keys(self):
        schema = action_schema()
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema)
        named = ('ENTER', 'ESC', 'UP', 'DOWN', 'LEFT', 'RIGHT', 'TAB', 'BACKSPACE',
                 'SPACE', 'PAGEUP', 'PAGEDOWN', 'HOME', 'END', 'DELETE')
        for key in (*map(chr, range(32, 127)), *named):
            with self.subTest(key=key):
                action = {'type': 'key', 'key': key, 'modifiers': ['CTRL', 'ALT', 'SHIFT']}
                validator.validate(action)
                self.assertEqual(validate_input(action), action)
        for key in (*map(chr, range(32)), '\x7f', 'CTRL', 'ALT', 'SHIFT', 'F1',
                    'Enter', 'jj', '', 'j\n', 'é'):
            with self.subTest(key=key):
                action = {'type': 'key', 'key': key, 'modifiers': []}
                self.assertFalse(validator.is_valid(action))
                with self.assertRaisesRegex(ControlError, 'Unsupported basic key'):
                    validate_input(action)

    def test_source_identity_has_original_receipt_time_and_no_per_read_field(self):
        value = {'schema': 'computer-source/1', 'session': 'a' * 32,
                 'source_id': 'a' * 32 + '-1', 'capture_id': 1, 'sha256': 'b' * 64,
                 'media_type': 'image/png', 'presented_ms': 1000, 'received_wall': 1.1,
                 'width': 96, 'height': 64, 'window_width': 96, 'window_height': 64,
                 'viewport': [0, 0, 96, 64]}
        self.assertEqual(source(json.loads(json.dumps(value))), value)
        with self.assertRaises(ControlError):
            source(dict(value, read_wall=2))
        with self.assertRaises(ControlError):
            source(dict(value, source_id='c' * 32 + '-1'))

    def test_current_schema_names_actor_ordinals_and_native_ids(self):
        from harness.computer import protocol

        self.assertEqual(
            (protocol.SCHEMA, protocol.OPERATION_SCHEMA, protocol.START_SCHEMA,
             protocol.READY_SCHEMA, protocol.STATUS_SCHEMA, protocol.SESSION_SCHEMA),
            ('computer-request/4', 'computer-operation/3', 'computer-start/2',
             'computer-ready/3', 'computer-status/4', 'computer-session/3'))
        self.assertEqual(protocol.actor_id_ordinal('actor-1024'), 1024)
        for actor in ('actor-0', 'actor-01', 'actor-+1', 'actor-1\n', 'actor-١', 1):
            with self.subTest(actor=actor), self.assertRaises(ControlError):
                protocol.actor_id_ordinal(actor)
        for identity in ('a' * 31, 'a' * 33, 'A' * 32, 'a' * 32 + '\n', 1):
            with self.subTest(identity=identity), self.assertRaises(ControlError):
                protocol.validate_native_id(identity)
        self.assertEqual(protocol.validate_native_id('f' * 32), 'f' * 32)

    def test_storage_policy_is_closed_and_rejects_invalid_numbers(self):
        from harness.computer import protocol

        policy = protocol.validate_storage_policy(protocol.DEFAULT_STORAGE_POLICY)
        self.assertEqual(policy, protocol.DEFAULT_STORAGE_POLICY)
        self.assertIsNot(policy, protocol.DEFAULT_STORAGE_POLICY)
        for invalid in (
            dict(policy, extra=1), dict(policy, floor_bytes=0), dict(policy, finish_bytes=-1),
            dict(policy, finish_bytes=False), dict(policy, finish_bytes=1.5),
            dict(policy, recent_frame_seconds=float('inf')), dict(policy, recent_frame_seconds=float('nan')),
            dict(policy, recent_frame_seconds=-1), dict(policy, pin_all_frames=1),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ControlError):
                protocol.validate_storage_policy(invalid)
