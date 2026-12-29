#!/usr/bin/env python
# -*- coding: utf-8 -*-

import sys
import unittest
import random
from unittest.mock import patch

sys.path.append('.')

import marionette.record_layer
import marionette.multiplexer


class Tests(unittest.TestCase):

    def test_callback_waits_for_complete_cell(self):
        cell = marionette.record_layer.Cell(1, 2, 3, 1)
        cell.set_payload('abc')
        data = marionette.record_layer.serialize(cell, 256).encode('latin-1')
        buffer = marionette.multiplexer.BufferIncoming()
        callback = self.fail
        buffer.addCallback(callback)
        with patch.object(marionette.multiplexer.reactor, 'callFromThread') as dispatch:
            for byte in data[:-1]:
                buffer.push(bytes([byte]))
            dispatch.assert_not_called()
            buffer.push(data[-1:])
            dispatch.assert_called_once_with(callback, cell)
            self.assertIsNone(buffer.pop())

    def test_pop_retains_partial_next_cell(self):
        first = marionette.record_layer.Cell(1, 2, 3, 1)
        second = marionette.record_layer.Cell(1, 2, 3, 2)
        data = second.to_string()
        buffer = marionette.multiplexer.BufferIncoming()
        buffer.push(first.to_string() + data[:8])
        self.assertEqual(buffer.pop(), first)
        self.assertIsNone(buffer.pop())
        buffer.push(data[8:])
        self.assertEqual(buffer.pop(), second)

    def test_invalid_cell_lengths(self):
        cell = marionette.record_layer.Cell(1, 2, 3, 1).to_string()
        for total, payload in [(0, 0), (len(cell) - 1, 0), (len(cell), 1)]:
            with self.subTest(total=total, payload=payload):
                header = (marionette.record_layer.long_to_bytes(total, 4) +
                          marionette.record_layer.long_to_bytes(payload, 4))
                data = header + cell[8:]
                buffer = marionette.multiplexer.BufferIncoming()
                buffer.push(header)
                with self.assertRaises(marionette.record_layer.UnserializeException):
                    buffer.pop()
                with self.assertRaises(marionette.record_layer.UnserializeException):
                    marionette.record_layer.unserialize(data)

    def test_serializeUnserialize_onBoundaries1(self):
        cell_expected = marionette.record_layer.Cell(1, 1, 1, 0)
        cell_expected.set_payload('XXX')
        cell_str = marionette.record_layer.serialize(cell_expected)
        cell_actual = marionette.record_layer.unserialize(cell_str)
        self.assertEqual(cell_actual, cell_expected)

    def test_serializeUnserialize_onBoundaries2(self):
        buffer = marionette.multiplexer.BufferIncoming()

        n = 100

        for i in range(n):
            cell_expected = marionette.record_layer.Cell(1, 1, 1, 0)
            cell_expected.set_payload('XXX' + str(i))
            cell_str = marionette.record_layer.serialize(cell_expected)
            buffer.push(cell_str)

        for i in range(n):
            cell_actual = buffer.pop()

            cell_expected = marionette.record_layer.Cell(1, 1, 1, 0)
            cell_expected.set_payload('XXX' + str(i))

            self.assertEqual(cell_actual, cell_expected)

    def test_serializeUnserialize_offBoundaries1(self):
        buffer = marionette.multiplexer.BufferIncoming()
        buffer.addCallback(None)

        n = 100

        for i in range(n):
            cell_expected = marionette.record_layer.Cell(1, 1, 1, 0)
            cell_expected.set_payload('XXX' + str(i))
            cell_str = marionette.record_layer.serialize(cell_expected)

            for c in cell_str:
                buffer.push(c)

        for i in range(n):
            cell_actual = buffer.pop()

            cell_expected = marionette.record_layer.Cell(1, 1, 1, 0)
            cell_expected.set_payload('XXX' + str(i))

            self.assertEqual(cell_actual, cell_expected)

    def test_pushPop_n1(self):
        cell_expected = marionette.record_layer.Cell(1, 1, 1, 0)
        cell_str = marionette.record_layer.serialize(cell_expected)

        buffer = marionette.multiplexer.BufferIncoming()
        buffer.push(cell_str)

        n = 1024
        cell_actual = buffer.pop()
        cell_str = marionette.record_layer.serialize(cell_actual, n)
        self.assertEqual(len(cell_str), n // 8)

    def test_pushPop_n2(self):
        buffer = marionette.multiplexer.BufferIncoming()

        cell_actual = buffer.pop()
        self.assertEqual(cell_actual, None)

    def test_pushPop_stream_id(self):
        for i in range(100):
            stream_id = random.randint(0, 2 ** 32)
            cell_expected = marionette.record_layer.Cell(1, 1,
                                                         stream_id, 0)
            cell_str = marionette.record_layer.serialize(cell_expected)

            buffer = marionette.multiplexer.BufferIncoming()
            buffer.push(cell_str)

            cell_actual = buffer.pop()
            self.assertEqual(cell_actual.get_stream_id(), stream_id)

    def test_wire_format_boundaries(self):
        rl = marionette.record_layer
        max_u32 = 2 ** 32 - 1
        all_bytes = bytes(range(256)).decode('latin-1')
        large_payload = ('a' * 4096)

        for value, blocksize, expected_len in [
            (0, 0, 1),
            (0, 1, 1),
            (0, 4, 4),
            (0xabc, 0, 2),
            (0xabc, 4, 4),
            (max_u32, 4, 4),
            (2 ** 32, 4, 8),
        ]:
            with self.subTest(value=value, blocksize=blocksize):
                encoded = rl.long_to_bytes(value, blocksize)
                self.assertEqual(len(encoded), expected_len)
                self.assertEqual(rl.bytes_to_long(encoded), value)
        self.assertEqual(rl.bytes_to_long(''), 0)

        cases = [
            (0, 0, 0, 0, 0, '', 0),
            (max_u32, max_u32, max_u32, max_u32, 255, '', 256),
            (1, 2, 3, 4, rl.NORMAL, all_bytes, 4096),
            (1, 2, 3, 4, rl.END_OF_STREAM, large_payload, 0),
        ]
        for uuid, inst, stream_id, seq_id, cell_type, payload, pad_to in cases:
            with self.subTest(stream_id=stream_id, plen=len(payload), pad_to=pad_to):
                expected = rl.Cell(uuid, inst, stream_id, seq_id, cell_type=cell_type)
                expected.set_payload(payload)
                wire = rl.serialize(expected, pad_to)
                self.assertIsInstance(wire, str)
                expected_len = max(rl.PAYLOAD_HEADER_SIZE_IN_BYTES + len(payload), pad_to // 8)
                self.assertEqual(len(wire), expected_len)
                actual = rl.unserialize(wire)
                self.assertEqual(actual, expected)
                self.assertEqual(actual.get_cell_type(), cell_type)

    def test_oversized_header_fields_raise_assertion_error(self):
        rl = marionette.record_layer
        invalid_cells = [
            rl.Cell(2 ** 32, 0, 0, 0),
            rl.Cell(0, 2 ** 32, 0, 0),
            rl.Cell(0, 0, 2 ** 32, 0),
            rl.Cell(0, 0, 0, 2 ** 32),
            rl.Cell(0, 0, -1, 0),
            rl.Cell(0, 0, 0, 0, cell_type=256),
            rl.Cell(0, 0, 0, 0, cell_type=-1),
        ]
        for cell in invalid_cells:
            with self.subTest(cell=(cell.get_model_uuid(), cell.get_model_instance_id(),
                                    cell.get_stream_id(), cell.get_seq_id(), cell.get_cell_type())):
                with self.assertRaises(AssertionError):
                    rl.serialize(cell)

    def test_malformed_lengths_raise_unserialize_exception(self):
        rl = marionette.record_layer
        valid = rl.Cell(1, 2, 3, 4).to_string()
        bad_inputs = [
            '',
            valid[:7],
            rl.long_to_bytes(25, 4) + rl.long_to_bytes(0, 4),
            valid[:24],
            rl.long_to_bytes(26, 4) + valid[4:],
            rl.long_to_bytes(25, 4) + rl.long_to_bytes(1, 4) + valid[8:],
            rl.long_to_bytes(0, 4) + valid[4:],
        ]
        for data in bad_inputs:
            with self.subTest(length=len(data)):
                with self.assertRaises(rl.UnserializeException):
                    rl.unserialize(data)


if __name__ == '__main__':
    unittest.main()
