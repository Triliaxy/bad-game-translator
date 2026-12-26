"""Fictional resources only. Exercise import, preview and checked mod output."""
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bgt import Settings, ROMFS, discover_romfs, execute
from formats import messages
from romfs import ROMFS_FOLDER, load_selection
from sarc import Archive, MAX_FILE, Scan, decode_yaz0, encode_yaz0
from test_msbt import control, sample_msbt


def literal(data):
    # Independent reference stream with only literal groups.
    return struct.pack(">4sIII", b"Yaz0", len(data), 128, 0) + b"".join(
        b"\xff" + data[i:i+8] for i in range(0, len(data), 8))


def fixture(files, order="<"):
    directory, names, contents = bytearray(), bytearray(), bytearray()
    for i, (name, data) in enumerate(files):
        attr = 0
        if name is not None:
            attr = 0x01000000 | (len(names)//4)
            names.extend(name.encode()+b"\0")
            names.extend(bytes(-len(names) % 4))
        contents.extend(bytes(-len(contents) % 128))
        directory.extend(struct.pack(order+"IIII", 17+i, attr, len(contents), len(contents)+len(data)))
        contents.extend(data)
    tables = (struct.pack(order+"4sHHI", b"SFAT", 12, len(files), 101) + directory
              + struct.pack(order+"4sHH", b"SFNT", 8, 0) + names)
    tables += bytes(-(20+len(tables)) % 128)
    base = len(tables)+20
    return (struct.pack(order+"4sHHIIHH", b"SARC", 20, 0xfeff, base+len(contents), base, 256, 0)
            + tables + contents)


def example():
    return literal(fixture([("text/demo.msbt", sample_msbt(["Hello"]))]))


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.rom = self.root/"romfs"
        self.folder = self.rom/"language/EUfr"
        self.folder.mkdir(parents=True)
        self.saved = self.root/"saved.json"
        self.work = self.root/"output"

    def test_yaz0(self):
        # One literal then copies with distance 1, in short and extended form.
        stream = struct.pack(">4sIII", b"Yaz0", 22, 32, 0) + b"\x80x\x10\0\0\0\0"
        self.assertEqual(decode_yaz0(stream), b"x"*22)
        for data in [b"Y", bytes(range(256))*20, b"abc"*5000, b"Z"*8193]:
            header = literal(data)[:16]
            packed = encode_yaz0(data, header)
            self.assertEqual(packed[:16], header)
            self.assertEqual(decode_yaz0(packed), data)
            self.assertEqual(decode_yaz0(packed, 37), data[:37])
            if len(data) > 1024:
                self.assertLess(len(packed), len(data))
        for bad in (b"", stream[:16], stream[:-1], stream[:16]+bytes(4),
                    struct.pack(">4sI8x", b"Yaz0", MAX_FILE+1), literal(b"x")[:16]+b"\0\0\0\0"):
            self.assertRaises(ValueError, decode_yaz0, bad)

    def test_romfs_round_trip(self):
        tag = control(3, 5, bytes(4))
        data = sample_msbt(["Hello {actor}", tag, "Go"])
        files = [("a/word.msbt", data), ("asset.bin", b"payload"),
                 ("b/word.MSBT", data), (None, b"unnamed")]
        plain = fixture(files, ">")
        packed = literal(fixture(files))
        (self.folder/"dialog.szs").write_bytes(packed)
        (self.folder/"plain.sarc").write_bytes(plain)
        (self.folder/"notes.txt").write_bytes(b"Go")
        (self.folder/"art.szs").write_bytes(literal(fixture([("image.bin", data)])))
        (self.folder/"bad.szs").write_bytes(b"Yaz0")
        (self.rom/"other.szs").write_bytes(example())
        result = discover_romfs(self.folder)
        selected = getattr(result, "paths", result)
        self.assertEqual(selected, tuple("language/EUfr/"+n for n in ("dialog.szs", "notes.txt", "plain.sarc")))
        longer = "A much longer sentence " * 15 + "end"
        self.saved.write_text(json.dumps({"Go":"Next", "Hello":longer}))
        settings = Settings(self.folder, game=ROMFS_FOLDER, fmt="Auto", output=ROMFS,
                            selection=selected, reuse=self.saved)
        with patch("bgt.model_run", side_effect=AssertionError):
            info = execute(settings, base=self.work)
            self.assertEqual((info["count"], info["files"], info["packed_msbt"]), (2, 3, 4))
            preview = execute(settings, "preview", base=self.work)
            result = execute(settings, "export", base=self.work)
            self.assertEqual(result["samples"], preview["samples"])
        out = result["output"]/"export/Bad Game Translator/romfs"
        self.assertEqual({p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}, set(selected))
        for name, old in [("dialog.szs", packed), ("plain.sarc", plain)]:
            self.assertEqual((self.folder/name).read_bytes(), old)
            before = Archive.read(old)
            after = Archive.read((out/"language/EUfr"/name).read_bytes())
            self.assertEqual(before.wrapper[8:], after.wrapper[8:])
            self.assertEqual(before.raw[6:8], after.raw[6:8])
            for a, b in zip(before.entries, after.entries, strict=True):
                self.assertEqual(a.path, b.path)
                self.assertEqual(b.start % 128, 0)
                self.assertEqual(before.raw[a.node:a.node+8], after.raw[b.node:b.node+8])
                value = after.raw[b.start:b.end]
                if not a.message:
                    self.assertEqual(value, before.raw[a.start:a.end])
                    continue
                row = next(messages(b.path, value))
                self.assertEqual(row["parts"], [longer+" {actor}", tag, "Next"])
                self.assertEqual(row["labels"], ["demo"])

    def test_single_file_and_yaz0_wrapped_msbt(self):
        self.saved.write_text('{"Hello":"Hi"}')
        for name, raw in [("one.szs", example()), ("two.yaz0", literal(sample_msbt(["Hello"])))]:
            path = self.folder/name
            path.write_bytes(raw)
            result = execute(Settings(path, fmt="MSBT", reuse=self.saved), "export", base=self.work)
            out = result["output"]/"export/patch"/name
            [(entry, body)] = Archive.read(out.read_bytes()).messages()
            self.assertEqual(next(messages(path, body))["text"], "Hi")
            self.assertEqual(path.read_bytes(), raw)

    def test_prevent_overwrite_and_cumulative_expansion(self):
        data = example()
        archive = Archive.read(data)
        target = self.folder/"existing.szs"
        target.write_bytes(b"keep")
        self.assertRaises(FileExistsError, archive.write, target, {})
        self.assertEqual(target.read_bytes(), b"keep")
        packed = encode_yaz0(archive.raw, archive.wrapper)
        self.assertLess(len(packed), len(archive.raw))
        paths = ("language/EUfr/first.szs", "language/EUfr/second.szs")
        for path in paths:
            (self.rom/path).write_bytes(packed)
        with patch("romfs.MAX_TOTAL", 2*len(archive.raw)-1):
            self.assertRaises(ValueError, load_selection, self.rom, paths, "", "")

    def test_limits_and_invalid_indices(self):
        path = self.folder/"one.szs"
        data = example()
        path.write_bytes(data)
        self.assertRaises(ValueError, Scan(remaining=70).contains_messages, path)
        self.assertRaises(ValueError, Archive.read, data, len(decode_yaz0(data))-1)
        with patch("romfs.MAX_TOTAL", 50):
            self.assertRaises(ValueError, load_selection, self.rom, ("language/EUfr/one.szs",), "", "")
        for name in ("../escape.msbt", "/outside.msbt", "bad\\file.msbt", "CON.msbt", "prod.keys"):
            self.assertRaises(ValueError, Archive.read, fixture([(name, b"bad"), ("ok.msbt", b".")]))
        self.assertRaises(ValueError, Archive.read, fixture([("a.msbt", b"a"), ("A.MSBT", b"b")]))
        valid = fixture([("a.msbt", b"first"), ("b.msbt", b"second")])
        for offset, val in [(8, 10), (12, 16), (20, 0), (36, 0xffffff), (44, 9999), (56, 1)]:
            bad = bytearray(valid)
            struct.pack_into("<I", bad, offset, val)
            self.assertRaises(ValueError, Archive.read, bytes(bad))
        path.write_bytes(data[:-3])
        self.assertRaises(ValueError, execute, Settings(path, fmt="MSBT"), base=self.work)
        self.assertFalse(self.work.exists())
