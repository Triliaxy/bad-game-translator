import struct
import unittest

from msbt import encoded, parse_text, sections


def control(group, tag, args=b""):
    return {"control": (struct.pack("<4H", 14, group, tag, len(args))+args).hex()}


def binary(chunks):
    data = bytearray(32)
    data[:10] = b"MsgStdBn" + b"\xff\xfe"
    data[12] = 1
    struct.pack_into("<H", data, 14, len(chunks))
    for name, body in chunks.items():
        data.extend(struct.pack("<4sI8x", name, len(body))+body)
        data.extend(b"\xab" * (-len(data) % 16))
    struct.pack_into("<I", data, 18, len(data))
    return bytes(data)


def sample_msbt(parts):
    names = struct.pack("<III", 1, 1, 12) + b"\x04demo" + bytes(4)
    return binary({b"LBL1": names, b"TSY1": bytes(4),
                   b"TXT2": struct.pack("<II", 1, 8) + encoded(parts), b"ATR1": b"metadata"})


class TestMSBT(unittest.TestCase):
    def test_control_bytes(self):
        begin = struct.pack("<HHHH", 14, 2, 0, 4) + b"\0\0\x0f\0"
        end = struct.pack("<HHH", 15, 2, 0)
        raw = begin + "Été\n😀".encode("utf-16le") + end + b"\0\0"
        self.assertEqual(parse_text(raw), [
            {"control": begin.hex()}, "Été\n😀", {"control": end.hex()}])

    def test_invalid(self):
        with self.assertRaises(ValueError):
            parse_text(b"x\0")
        with self.assertRaises(ValueError):
            parse_text(b"\0\0y\0")
        with self.assertRaises(ValueError):
            sections(b"invalid")
