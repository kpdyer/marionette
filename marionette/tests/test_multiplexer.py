#!/usr/bin/env python3
"""
Unit tests for marionette.multiplexer module.
"""

import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, '.')

import marionette.multiplexer
import marionette.record_layer


class TestMarionetteStream(unittest.TestCase):
    """Test MarionetteStream class."""

    def setUp(self):
        """Set up test fixtures."""
        self.incoming = marionette.multiplexer.BufferIncoming()
        self.outgoing = marionette.multiplexer.BufferOutgoing()
        self.stream_id = 12345

    def test_stream_creation(self):
        """Test creating a stream."""
        stream = marionette.multiplexer.MarionetteStream(
            self.incoming, self.outgoing, self.stream_id)
        
        self.assertEqual(stream.get_stream_id(), self.stream_id)
        self.assertEqual(stream.peek(), '')

    def test_stream_buffer_operations(self):
        """Test stream buffer operations."""
        stream = marionette.multiplexer.MarionetteStream(
            self.incoming, self.outgoing, self.stream_id)
        
        # Test peek on empty buffer
        self.assertEqual(stream.peek(), '')
        
        # Test pop on empty buffer
        buffer = stream.pop()
        self.assertEqual(buffer, '')

    def test_stream_terminate(self):
        """Test terminating a stream."""
        stream = marionette.multiplexer.MarionetteStream(
            self.incoming, self.outgoing, self.stream_id)
        
        # Should not raise exception
        stream.terminate()


class TestBufferOutgoing(unittest.TestCase):
    """Test BufferOutgoing class."""

    def setUp(self):
        """Set up test fixtures."""
        self.buffer = marionette.multiplexer.BufferOutgoing()

    def test_buffer_creation(self):
        """Test creating a buffer."""
        self.assertIsNotNone(self.buffer)

    def test_terminate_before_first_write(self):
        self.buffer.terminate(1)
        self.assertEqual(self.buffer.has_data_for_any_stream(), 1)
        end = self.buffer.pop(1, 2)
        self.assertEqual(end.get_cell_type(), marionette.record_layer.END_OF_STREAM)
        self.assertEqual(end.get_stream_id(), 1)
        self.assertEqual(end.get_seq_id(), 1)
        self.assertIsNone(self.buffer.has_data_for_any_stream())
        self.assertIsNone(self.buffer.pop(1, 2))
        self.assertNotIn(1, self.buffer.sequence_nums)

    def test_terminate_after_queued_data(self):
        self.buffer.push(1, b"data")
        self.buffer.terminate(1)
        self.assertEqual(self.buffer.pop(1, 2).get_payload(), "data")
        self.assertEqual(self.buffer.has_data_for_any_stream(), 1)
        end = self.buffer.pop(1, 2, 512)
        self.assertEqual(end.get_cell_type(), marionette.record_layer.END_OF_STREAM)
        self.assertEqual(end.get_seq_id(), 2)
        self.assertIsNone(self.buffer.has_data_for_any_stream())

    def test_compaction_thresholds_and_exact_drain(self):
        header_bits = marionette.record_layer.PAYLOAD_HEADER_SIZE_IN_BITS
        self.buffer.push(7, b"a" * 8448)
        self.assertTrue(self.buffer.has_data(7))
        self.assertIn(7, self.buffer.streams_with_data_)

        # 4096 < 8448 // 2 (4224): offset advances without compacting.
        cell1 = self.buffer.pop(1, 2, header_bits + 4096 * 8)
        self.assertEqual(len(cell1.get_payload()), 4096)
        self.assertEqual(self.buffer.offsets_[7], 4096)
        self.assertEqual(len(self.buffer.fifo_[7]), 8448)
        self.assertIn(7, self.buffer.streams_with_data_)

        # 4352 >= 4096 and >= 4224: compacts in place and resets offset.
        cell2 = self.buffer.pop(1, 2, header_bits + 256 * 8)
        self.assertEqual(len(cell2.get_payload()), 256)
        self.assertEqual(self.buffer.offsets_[7], 0)
        self.assertEqual(len(self.buffer.fifo_[7]), 4096)
        self.assertTrue(self.buffer.has_data(7))
        self.assertIn(7, self.buffer.streams_with_data_)

        # Exact drain removes buffer, offset, and streams_with_data_ entry.
        cell3 = self.buffer.pop(1, 2, header_bits + 4096 * 8)
        self.assertEqual(len(cell3.get_payload()), 4096)
        self.assertNotIn(7, self.buffer.fifo_)
        self.assertNotIn(7, self.buffer.offsets_)
        self.assertNotIn(7, self.buffer.streams_with_data_)
        self.assertFalse(self.buffer.has_data(7))
        self.assertEqual(self.buffer.peek(7), '')
        self.assertIsNone(self.buffer.has_data_for_any_stream())

    def test_compaction_waits_below_4096_bytes(self):
        header_bits = marionette.record_layer.PAYLOAD_HEADER_SIZE_IN_BITS
        self.buffer.push(3, b"b" * 8192)

        cell1 = self.buffer.pop(1, 2, header_bits + 4095 * 8)
        self.assertEqual(len(cell1.get_payload()), 4095)
        self.assertEqual(self.buffer.offsets_[3], 4095)
        self.assertEqual(len(self.buffer.fifo_[3]), 8192)

        cell2 = self.buffer.pop(1, 2, header_bits + 1 * 8)
        self.assertEqual(len(cell2.get_payload()), 1)
        self.assertEqual(self.buffer.offsets_[3], 0)
        self.assertEqual(len(self.buffer.fifo_[3]), 4096)

    def test_latin1_full_byte_range_roundtrip(self):
        raw = bytes(range(256))
        expected = raw.decode('latin-1')
        self.buffer.push(1, raw)
        self.buffer.push(2, expected)

        self.assertEqual(self.buffer.peek(1), expected)
        self.assertEqual(self.buffer.peek(2), expected)

        for stream_id in (1, 2):
            with self.buffer.lock_:
                self.assertEqual(self.buffer.has_data(stream_id), True)
        payloads = {}
        while self.buffer.has_data_for_any_stream() is not None:
            cell = self.buffer.pop(1, 2)
            payloads[cell.get_stream_id()] = cell.get_payload()
            self.assertIsInstance(cell.get_payload(), str)

        self.assertEqual(payloads, {1: expected, 2: expected})
        self.assertEqual(self.buffer.streams_with_data_, set())

    def test_stream_zero_and_cover_cell(self):
        cover = self.buffer.pop(1, 2, 512)
        self.assertEqual(cover.get_stream_id(), 0)
        self.assertEqual(cover.get_seq_id(), 1)
        self.assertEqual(cover.get_payload(), '')

        self.buffer.push(0, b"zero")
        self.assertTrue(self.buffer.has_data(0))
        self.assertEqual(self.buffer.has_data_for_any_stream(), 0)
        self.assertEqual(self.buffer.peek(0), "zero")

        cell = self.buffer.pop(1, 2)
        self.assertEqual(cell.get_stream_id(), 0)
        self.assertEqual(cell.get_seq_id(), 1)
        self.assertEqual(cell.get_payload(), "zero")
        self.assertNotIn(0, self.buffer.streams_with_data_)
        self.assertFalse(self.buffer.has_data(0))


class TestBufferIncoming(unittest.TestCase):
    """Test BufferIncoming class."""

    def setUp(self):
        """Set up test fixtures."""
        self.buffer = marionette.multiplexer.BufferIncoming()

    def test_buffer_creation(self):
        """Test creating a buffer."""
        self.assertIsNotNone(self.buffer)

    def test_add_callback(self):
        """Test adding callback."""
        callback_called = []
        
        def test_callback(cell):
            callback_called.append(cell)
        
        # Should not raise exception
        self.buffer.addCallback(test_callback)

    def _make_cell_bytes(self, stream_id, seq_id, payload=b'',
                         cell_type=marionette.record_layer.NORMAL):
        cell = marionette.record_layer.Cell(
            1, 2, stream_id, seq_id, cell_type=cell_type)
        cell.set_payload(payload.decode('latin-1'))
        return marionette.record_layer.serialize(cell).encode('latin-1')

    def test_compaction_thresholds_and_exact_drain(self):
        # 33 cells x 256 bytes = 8448 bytes.
        payload = bytes(range(231))
        for seq_id in range(1, 34):
            self.buffer.push(self._make_cell_bytes(1, seq_id, payload))

        for _ in range(16):
            cell = self.buffer.pop()
            self.assertEqual(cell.get_payload(), payload.decode('latin-1'))
        self.assertEqual(self.buffer.fifo_offset_, 4096)
        self.assertEqual(len(self.buffer.fifo_), 8448)

        # 17th cell crosses len(fifo_) // 2 (4224) and compacts.
        cell = self.buffer.pop()
        self.assertEqual(cell.get_seq_id(), 17)
        self.assertEqual(self.buffer.fifo_offset_, 0)
        self.assertEqual(len(self.buffer.fifo_), 4096)

        for seq_id in range(18, 34):
            self.assertEqual(self.buffer.pop().get_seq_id(), seq_id)
        self.assertEqual(self.buffer.fifo_offset_, 0)
        self.assertEqual(len(self.buffer.fifo_), 0)
        self.assertIsNone(self.buffer.pop())

    def test_latin1_roundtrip_and_partial_rollback(self):
        raw = bytes(range(256))
        wire = self._make_cell_bytes(5, 1, raw)

        # Less than 8 bytes.
        self.buffer.push(wire[:7])
        self.assertIsNone(self.buffer.pop())
        self.assertEqual(self.buffer.fifo_offset_, 0)

        # Header complete, body incomplete.
        self.buffer.push(wire[7:20])
        self.assertIsNone(self.buffer.pop())
        self.assertEqual(self.buffer.fifo_offset_, 0)

        # Final slice completes the cell.
        self.buffer.push(wire[20:].decode('latin-1'))
        cell = self.buffer.pop()
        self.assertIsInstance(cell.get_payload(), str)
        self.assertEqual(cell.get_payload(), raw.decode('latin-1'))
        self.assertEqual(self.buffer.fifo_offset_, 0)
        self.assertEqual(len(self.buffer.fifo_), 0)

    def test_malformed_header_does_not_advance_offset(self):
        bad = (marionette.record_layer.long_to_bytes(24, 4) +
               marionette.record_layer.long_to_bytes(0, 4)).encode('latin-1')
        self.buffer.push(bad)
        with self.assertRaises(marionette.record_layer.UnserializeException):
            self.buffer.pop()
        self.assertEqual(self.buffer.fifo_offset_, 0)
        self.assertEqual(len(self.buffer.fifo_), 8)

    def test_out_of_order_dequeue_and_stream_zero_dispatch(self):
        delivered = []
        self.buffer.addCallback(delivered.append)

        def immediate(fn, *args, **kwargs):
            fn(*args, **kwargs)

        with patch.object(marionette.multiplexer.reactor, 'callFromThread',
                          side_effect=immediate):
            self.buffer.push(self._make_cell_bytes(0, 1, b'zero'))
            self.assertEqual([c.get_payload() for c in delivered], ['zero'])
            self.assertNotIn(0, self.buffer.output_q)

            self.buffer.push(self._make_cell_bytes(2, 2, b'two'))
            self.buffer.push(self._make_cell_bytes(
                2, 3, b'', cell_type=marionette.record_layer.END_OF_STREAM))
            self.assertEqual(len(delivered), 1)

            self.buffer.push(self._make_cell_bytes(2, 1, b'one'))
            self.assertEqual(
                [(c.get_stream_id(), c.get_seq_id(), c.get_payload())
                 for c in delivered],
                [(0, 1, 'zero'), (2, 1, 'one'), (2, 2, 'two'), (2, 3, '')])
            self.assertNotIn(2, self.buffer.output_q)


if __name__ == '__main__':
    unittest.main()
