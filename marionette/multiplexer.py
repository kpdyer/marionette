#!/usr/bin/env python
# -*- coding: utf-8 -*-

import random
import threading
import heapq
import time

from twisted.internet import reactor
from twisted.python import log

import marionette.record_layer


class MarionetteStream(object):

    def __init__(
            self,
            multiplexer_incoming,
            multiplexer_outgoing,
            stream_id,
            srv_queue=None):
        self.multiplexer_incoming_ = multiplexer_incoming
        self.multiplexer_outgoing_ = multiplexer_outgoing
        self.stream_id_ = stream_id
        self.srv_queue = srv_queue
        self.buffer_ = ''
        self.host = None

    def terminate(self):
        self.multiplexer_outgoing_.terminate(self.stream_id_)
        if self.host:
            self.host.terminate(self.stream_id_)

    def get_stream_id(self):
        return self.stream_id_

    def push(self, data):
        self.multiplexer_outgoing_.push(self.stream_id_, data)

    def pop(self):
        retval = self.buffer_
        self.buffer_ = ''
        return retval

    def peek(self):
        return self.buffer_


_COMPACT_THRESHOLD = 4096


def _to_latin1_bytes(data):
    if isinstance(data, str):
        return data.encode('latin-1')
    return data


def _compact_buffer(buf, offset):
    if offset >= len(buf):
        buf.clear()
        return 0
    if offset >= _COMPACT_THRESHOLD and offset >= len(buf) // 2:
        del buf[:offset]
        return 0
    return offset


class BufferOutgoing(object):

    def __init__(self):
        self.fifo_ = {}
        self.offsets_ = {}
        self.terminate_ = set()
        self.streams_with_data_ = set()
        self.sequence_nums = {}
        self.lock_ = threading.RLock()

    def _remaining(self, stream_id):
        buf = self.fifo_.get(stream_id)
        if buf is None:
            return 0
        return len(buf) - self.offsets_.get(stream_id, 0)

    def _consume(self, stream_id, count):
        buf = self.fifo_[stream_id]
        offset = self.offsets_.get(stream_id, 0)
        end = offset + max(0, count)
        payload = buf[offset:end].decode('latin-1')
        new_offset = _compact_buffer(buf, end)
        if new_offset == 0 and len(buf) == 0:
            self.fifo_.pop(stream_id, None)
            self.offsets_.pop(stream_id, None)
        else:
            self.offsets_[stream_id] = new_offset
        return payload

    def push(self, stream_id, s):
        with self.lock_:
            data = _to_latin1_bytes(s)
            buf = self.fifo_.get(stream_id)
            if buf is None:
                buf = bytearray()
                self.fifo_[stream_id] = buf
                self.offsets_[stream_id] = 0
            buf.extend(data)

            if len(data) > 0:
                self.streams_with_data_.add(stream_id)

            return True

    def pop(self, model_uuid, model_instance_id, n=0):
        with self.lock_:
            assert model_uuid is not None
            assert model_instance_id is not None

            cell_obj = None

            stream_id = self.has_data_for_any_stream() or 0

            if not self.sequence_nums.get(stream_id):
                self.sequence_nums[stream_id] = 1
            if stream_id == 0:
                sequence_id = 1
            else:
                sequence_id = self.sequence_nums[stream_id]
                self.sequence_nums[stream_id] += 1

            # determine if we should terminate the stream
            if stream_id in self.terminate_ and self._remaining(stream_id) == 0:
                cell_obj = marionette.record_layer.Cell(
                    model_uuid,
                    model_instance_id,
                    stream_id,
                    sequence_id,
                    n,
                    marionette.record_layer.END_OF_STREAM)

                self.terminate_.remove(stream_id)
                self.fifo_.pop(stream_id, None)
                self.offsets_.pop(stream_id, None)
                del self.sequence_nums[stream_id]
                return cell_obj

            if n > 0:
                if self.has_data(stream_id):
                    cell_obj = marionette.record_layer.Cell(
                        model_uuid,
                        model_instance_id,
                        stream_id,
                        sequence_id,
                        n)
                    payload_length = (
                        n - marionette.record_layer.PAYLOAD_HEADER_SIZE_IN_BITS) // 8
                    cell_obj.set_payload(self._consume(stream_id, payload_length))
                else:
                    cell_obj = marionette.record_layer.Cell(
                        model_uuid,
                        model_instance_id,
                        0,
                        sequence_id,
                        n)
            else:
                if self.has_data(stream_id):
                    cell_obj = marionette.record_layer.Cell(
                        model_uuid,
                        model_instance_id,
                        stream_id,
                        sequence_id)
                    cell_obj.set_payload(
                        self._consume(stream_id, self._remaining(stream_id)))

            if self._remaining(stream_id) == 0:
                self.streams_with_data_.discard(stream_id)

            return cell_obj

    def peek(self, stream_id):
        with self.lock_:
            buf = self.fifo_.get(stream_id)
            if buf is None:
                return ''
            offset = self.offsets_.get(stream_id, 0)
            if offset >= len(buf):
                return ''
            return buf[offset:].decode('latin-1')

    def has_data(self, stream_id):
        with self.lock_:
            return self._remaining(stream_id) > 0

    def has_data_for_any_stream(self):
        """Return a stream with queued data or a pending end-of-stream cell."""
        with self.lock_:
            pending = self.streams_with_data_ | self.terminate_
            return random.choice(list(pending)) if pending else None

    def terminate(self, stream_id):
        with self.lock_:
            self.terminate_.add(stream_id)


class BufferIncoming(object):

    # Default timeout for orphaned streams (seconds)
    DEFAULT_STREAM_TIMEOUT = 300  # 5 minutes

    def __init__(self, stream_timeout=None):
        self.fifo_ = bytearray()
        self.fifo_offset_ = 0
        self.output_q = {}
        self.curr_seq_id = {}
        self.stream_last_activity = {}  # Track last activity time for each stream
        self.stream_timeout = stream_timeout or self.DEFAULT_STREAM_TIMEOUT
        self.callback_ = None
        self.lock_ = threading.RLock()

    def addCallback(self, callback):
        with self.lock_:
            self.callback_ = callback

    def dequeue(self, cell_stream_id):
        with self.lock_:
            # Update last activity time
            self.stream_last_activity[cell_stream_id] = time.time()
            
            remove_keys = set()
            while (len(self.output_q[cell_stream_id]) > 0 and
                self.output_q[cell_stream_id][0].get_seq_id() == self.curr_seq_id[cell_stream_id]):
                
                cell_obj = heapq.heappop(self.output_q[cell_stream_id])
                self.curr_seq_id[cell_stream_id] += 1

                log.msg("Stream %d Dequeue ID %d" % 
                    (cell_stream_id,cell_obj.get_seq_id()))

                if cell_obj.get_cell_type() == marionette.record_layer.END_OF_STREAM:
                    log.msg("Removing Stream %d" % (cell_stream_id))
                    remove_keys.add(cell_stream_id)

                reactor.callFromThread(self.callback_, cell_obj)

            for key in remove_keys:
                self._cleanup_stream(key)

    def enqueue(self, cell_obj, cell_stream_id):
        with self.lock_:
            # Update last activity time
            self.stream_last_activity[cell_stream_id] = time.time()
            
            if cell_stream_id not in self.output_q:
                self.output_q[cell_stream_id] = []
                self.curr_seq_id[cell_stream_id] = 1
            heapq.heappush(self.output_q[cell_stream_id],cell_obj)
            log.msg("Stream %d Enqueue ID %d" % (cell_stream_id,cell_obj.get_seq_id()))

    def push(self, s):
        with self.lock_:
            self.fifo_.extend(_to_latin1_bytes(s))

        if self.callback_:
            while True:
                cell_obj = self.pop()
                if cell_obj:
                    cell_stream_id = cell_obj.get_stream_id()
                    if cell_stream_id > 0:
                        self.enqueue(cell_obj, cell_stream_id)
                        self.dequeue(cell_stream_id)
                    else:
                        reactor.callFromThread(self.callback_, cell_obj)
                    continue
                else:
                    break

        return True

    def pop(self):
        with self.lock_:
            offset = self.fifo_offset_
            if len(self.fifo_) - offset < 8:
                return None
            header = self.fifo_[offset:offset + 8].decode('latin-1')
            cell_len, _ = marionette.record_layer.read_cell_lengths(header)
            if len(self.fifo_) - offset < cell_len:
                return None

            cell_str = self.fifo_[offset:offset + cell_len].decode('latin-1')
            cell = marionette.record_layer.unserialize(cell_str)
            self.fifo_offset_ = _compact_buffer(self.fifo_, offset + cell_len)
            return cell

    def _cleanup_stream(self, stream_id):
        """Clean up resources for a stream."""
        with self.lock_:
            if stream_id in self.output_q:
                del self.output_q[stream_id]
            if stream_id in self.curr_seq_id:
                del self.curr_seq_id[stream_id]
            if stream_id in self.stream_last_activity:
                del self.stream_last_activity[stream_id]

    def cleanup_orphaned_streams(self):
        """
        Clean up streams that haven't been active for longer than the timeout.
        Returns the number of streams cleaned up.
        """
        with self.lock_:
            current_time = time.time()
            orphaned_streams = []
            
            for stream_id, last_activity in list(self.stream_last_activity.items()):
                if current_time - last_activity > self.stream_timeout:
                    orphaned_streams.append(stream_id)
            
            for stream_id in orphaned_streams:
                log.msg("Cleaning up orphaned stream %d (inactive for %.1f seconds)" %
                       (stream_id, current_time - self.stream_last_activity.get(stream_id, 0)))
                self._cleanup_stream(stream_id)
            
            return len(orphaned_streams)
