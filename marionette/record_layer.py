#!/usr/bin/env python
# -*- coding: utf-8 -*-

import struct
from functools import total_ordering

PAYLOAD_HEADER_SIZE_IN_BITS = 200
PAYLOAD_HEADER_SIZE_IN_BYTES = PAYLOAD_HEADER_SIZE_IN_BITS // 8
_HEADER_STRUCT = struct.Struct('>IIIIIIB')
_LENGTHS_STRUCT = struct.Struct('>II')

NORMAL = 0x1
END_OF_STREAM = 0x2
NEGOTIATE = 0x3


@total_ordering
class Cell(object):

    def __init__(self, model_uuid, model_instance_id, stream_id, seq_id,
                 length=0, cell_type=NORMAL):
        assert stream_id is not None

        self.cell_type_ = cell_type
        self.payload_ = ''
        self.payload_length_ = 0
        self.sequence_id_ = seq_id
        self.cell_length_ = length
        self.stream_id_ = stream_id
        self.model_uuid_ = model_uuid
        self.model_instance_id_ = model_instance_id

    def __lt__(self, other):
        return self.get_seq_id() < other.get_seq_id()

    def __eq__(self, other):
        retval = (
            self.get_payload() == other.get_payload()) and (
            self.get_stream_id() == other.get_stream_id()) and (
            self.get_model_uuid() == other.get_model_uuid()) and (
                self.get_model_instance_id() == other.get_model_instance_id()) and (
                    self.get_seq_id() == other.get_seq_id())
        return retval

    def get_cell_type(self):
        return self.cell_type_

    def get_payload(self):
        return str(self.payload_)

    def set_payload(self, payload):
        self.payload_ = payload

    def get_stream_id(self):
        return int(self.stream_id_)

    def get_model_uuid(self):
        return self.model_uuid_

    def get_model_instance_id(self):
        return self.model_instance_id_

    def get_seq_id(self):
        return int(self.sequence_id_)

    def is_valid(self):
        retval = True
        return retval

    def to_string(self):
        return serialize(self, self.cell_length_)


class EndOfStreamException(Exception):

    def set_stream_id(self, stream_id):
        self.stream_id_ = stream_id

    def get_stream_id(self):
        return self.stream_id_


def pad_to_bytes(n, val):
    val = str(val)
    if len(val) < n:
        return '\x00' * (n - len(val)) + val
    return val


def long_to_bytes(N, blocksize=1):
    """Given an input integer ``N``, ``long_to_bytes`` returns the representation of ``N`` in bytes.
    If ``blocksize`` is greater than ``1`` then the output string will be right justified and then padded with zero-bytes,
    such that the return values length is a multiple of ``blocksize``.
    """
    length = max(1, (N.bit_length() + 7) // 8)
    bytestring = N.to_bytes(length, 'big')

    if blocksize > 0 and length % blocksize != 0:
        bytestring = b'\x00' * (blocksize - (length % blocksize)) + bytestring

    return bytestring.decode('latin-1')


def bytes_to_long(bytestring):
    """Given a ``bytestring`` returns its integer representation ``N``.
    """
    if not bytestring:
        return 0
    return int.from_bytes(bytestring.encode('latin-1'), 'big')


# cell format
#   total cell length - 4 bytes
#   payload length - 4 bytes
#   model uuid - 4 bytes
#   model instance id - 4 bytes
#   stream ID - 4 bytes
#   sequence ID - 4 bytes
#   cell type - 1 byte
#   payload (variable)
#   padding (variable)


def serialize(cell_obj, pad_to=0):
    stream_id = cell_obj.get_stream_id()
    model_uuid = cell_obj.get_model_uuid()
    model_instance_id = cell_obj.get_model_instance_id()
    seq_id = cell_obj.get_seq_id()
    payload = cell_obj.get_payload()
    payload_len = len(payload)
    pad_len = max(0, (pad_to // 8) - payload_len - PAYLOAD_HEADER_SIZE_IN_BYTES)
    cell_len = PAYLOAD_HEADER_SIZE_IN_BYTES + payload_len + pad_len
    cell_type = cell_obj.get_cell_type()

    try:
        header = _HEADER_STRUCT.pack(
            cell_len,
            payload_len,
            model_uuid,
            model_instance_id,
            stream_id,
            seq_id,
            cell_type,
        ).decode('latin-1')
    except struct.error as exc:
        raise AssertionError(str(exc)) from exc

    if pad_len:
        return header + payload + ('\x00' * pad_len)
    if payload_len:
        return header + payload
    return header


def read_cell_lengths(cell_str):
    """Read and validate the two length fields at the start of a cell."""
    if len(cell_str) < 8:
        raise UnserializeException()
    cell_len, payload_len = _LENGTHS_STRUCT.unpack_from(
        cell_str[:8].encode('latin-1'))
    if PAYLOAD_HEADER_SIZE_IN_BYTES + payload_len > cell_len:
        raise UnserializeException()
    return cell_len, payload_len


def unserialize(cell_str):
    if len(cell_str) < PAYLOAD_HEADER_SIZE_IN_BYTES:
        raise UnserializeException()
    (cell_len,
     payload_len,
     model_uuid,
     model_instance_id,
     stream_id,
     seq_id,
     cell_type) = _HEADER_STRUCT.unpack_from(
        cell_str[:PAYLOAD_HEADER_SIZE_IN_BYTES].encode('latin-1'))
    if (PAYLOAD_HEADER_SIZE_IN_BYTES + payload_len > cell_len or
            cell_len != len(cell_str)):
        raise UnserializeException()

    payload = cell_str[PAYLOAD_HEADER_SIZE_IN_BYTES:
                       PAYLOAD_HEADER_SIZE_IN_BYTES + payload_len]

    retval = Cell(
        model_uuid,
        model_instance_id,
        stream_id,
        seq_id,
        payload_len,
        cell_type)
    retval.set_payload(payload)

    return retval


class UnserializeException(Exception):
    pass
