"""Source-only wire invariants; native behavior requires computer_native_check.

These checks deliberately do not qualify fixture behavior with a simulated bridge.
"""
import struct
import unittest

from harness.computer import protocol



class ComputerWireTests(unittest.TestCase):
    def test_framing_uses_utf8_header_byte_length_and_raw_png(self):
        png = b'\x89PNG\r\n\x1a\n\x00\xff'
        value = dict(schema='computer-receipt/2', id='a' * 32, session='b' * 32,
                     disposition='delivered', emitted_events=0, reason='hé✓',
                     frame=dict(name='frame-1.png', capture_id=1, presented_ms=1,
                                width=1, height=1, window_width=1, window_height=1, viewport=[0, 0, 1, 1]))
        data = protocol.encode_packet('receipt', value, png)
        size = struct.unpack('!I', data[:4])[0]
        header = protocol.wire_header(protocol.decode_json(data[4:4 + size]))
        protocol.receipt(header['value'], identity='a' * 32, session='b' * 32)
        self.assertEqual(header['value'], value)
        self.assertEqual(header['payload_bytes'], len(png))
        self.assertEqual(data[4 + size:], png)

    def test_current_closed_wire_refuses_legacy_and_nonreceipt_payload(self):
        for header in (
            dict(schema='computer-wire/0', kind='request', value={}, payload_bytes=0),
            dict(schema=protocol.WIRE_SCHEMA, kind='request', value={}, payload_bytes=1),
            dict(schema=protocol.WIRE_SCHEMA, kind='state', value={}, payload_bytes=True),
            dict(schema=protocol.WIRE_SCHEMA, kind='receipt', value={}, payload_bytes=0, extra=1),
        ):
            with self.subTest(header=header), self.assertRaises(protocol.ControlError):
                protocol.wire_header(header)

    def test_current_request_preserves_fixed_width_native_id_on_wire(self):
        identity = f'{2**96:032x}'
        value = dict(schema=protocol.SCHEMA, id=identity, session='b' * 32, kind='pause',
                     expires_ms=1, continue_ms=1, input=None)
        packet = protocol.encode_packet('request', value)
        header = protocol.wire_header(protocol.decode_json(packet[4:]))
        self.assertEqual(header['value']['schema'], 'computer-request/4')
        self.assertEqual(protocol.validate_native_id(header['value']['id']), identity)

    def test_python_producer_rejects_duplicate_keys(self):
        with self.assertRaises(protocol.ControlError):
            protocol.decode_json(b'{"id":"a","id":"b"}')




if __name__ == '__main__':
    unittest.main()
