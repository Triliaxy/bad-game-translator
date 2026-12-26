from hashlib import sha256
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

import zstandard
from archives import safe_name, source, Sink, TEXT
from bgt import (Settings, discover_romfs, execute, route, ROMFS, LANGUAGES, job_identity,
                 last_seed, new_seed, valid_seed, verify_model_files, SEED_LIMIT,
                 MODEL_FILES, MODEL_REVISION, MODEL_SHA)
from msbt import messages
from formats import segment
from romfs import ROMFS_FOLDER, language_hint, load_selection
from test_msbt import sample_msbt, control
from jobs import write, read


class StudioTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.work = self.root/"out"

    def run_export(self, p, fmt, mapping, **kwargs):
        original = p.read_bytes()
        export = self.root/"mapping.json"
        write(export, mapping)
        s = Settings(p, fmt=fmt, reuse=export, **kwargs)
        with patch("bgt.model_run", side_effect=AssertionError("calcul interdit")):
            info = execute(s, base=self.work)
            self.assertEqual(info["count"], len(mapping))
            preview = execute(s, "preview", base=self.work)
            result = execute(s, "export", base=self.work)
            self.assertEqual(result["samples"], preview["samples"])
        self.assertEqual(p.read_bytes(), original)
        self.assertEqual(read(result["output"]/"traductions.json"), mapping)
        return result["output"]/"export"

    def test_json(self):
        p = self.root/"dialog.json"
        write(p, [{"id": "stay", "text": "Hi {name} <b>star</b>!", "next": {"text": "Run"}}])
        out = self.run_export(p, "JSON", {"Hi": "Salut", "star": "étoile", "Run": "Cours"})
        row = read(out/"patch"/p.name)[0]
        self.assertEqual(row, {"id": "stay", "text": "Salut {name} <b>étoile</b>!", "next": {"text": "Cours"}})
        write(p, {"id": "immutable", "x": "Now"})
        out = self.run_export(p, "JSON", {"Now": "Ici"}, field="*")
        self.assertEqual(read(out/"patch"/p.name), {"id": "immutable", "x": "Ici"})
        with self.assertRaises(ValueError):
            execute(Settings(p, fmt="JSON", field="id"), base=self.work)
        p.write_text('{"text":"a","text":"b"}')
        with self.assertRaises(ValueError):
            execute(Settings(p, fmt="JSON"), base=self.work)

    def test_columns(self):
        for fmt, sep in (("CSV", ";"), ("TSV", "\t")):
            p = self.root/("level."+fmt.lower())
            p.write_bytes(f"id{sep}text\r\nA1{sep}Hello %02d\r\n".encode())
            out = self.run_export(p, fmt, {"Hello": "Bonjour"})
            self.assertEqual((out/"patch"/p.name).read_bytes(),
                             f"id{sep}text\r\nA1{sep}Bonjour %02d\r\n".encode())
            with self.assertRaises(ValueError):
                self.run_export(p, fmt, {"Hello": "=BAD()"})

    def test_msbt(self):
        p = self.root/"scene.msbt"
        tag = control(3, 0, bytes(4))
        p.write_bytes(sample_msbt(["Hi \ue003", tag, "Go\nNow"]))
        out = self.run_export(p, "MSBT", {"Hi": "Salut", "Go": "Va", "Now": "Ici"}, output=ROMFS)
        row = next(messages(out/"Bad Game Translator"/"romfs"/p.name))
        self.assertEqual(row["parts"], ["Salut \ue003", tag, "Va\nIci"])
        self.assertEqual(row["labels"], ["demo"])

    def test_romfs_mixed_mod(self):
        rom = self.root/"dump/romfs"
        folder = rom/"Data/Loc/en-US"
        folder.mkdir(parents=True)
        across = rom/"Data/Loc/fr-FR"
        across.mkdir()
        (across/"lines.txt").write_text("Bonjour")
        (folder/"lines.txt").write_bytes(b"Hello {actor}\r\n")
        (folder/"stats.json").write_text('{"id":"keep"}')
        (folder/"menu.json").write_text('{"id":"keep","line":"Hello"}')
        (folder/"a.csv").write_bytes(b"id,words\r\n1,Exit\r\n")
        (folder/"b.tsv").write_bytes(b"id\twords\n2\tWait\n")
        tag = control(3, 0, bytes(4))
        (folder/"demo.MSBT").write_bytes(sample_msbt(["Hello", tag, "Wait"]))
        (folder/"keys.txt").write_text("Ignored")
        (folder/"image.bin").write_bytes(bytes(30))
        (rom.parent/"external.txt").write_text("Ignored")
        before = {p: p.read_bytes() for p in rom.rglob("*") if p.is_file()}
        all_paths = discover_romfs(rom.parent)
        self.assertEqual(all_paths, discover_romfs(rom))
        self.assertEqual(len(all_paths), 7)
        selection = discover_romfs(folder)
        self.assertEqual(len(selection), 6)
        self.assertEqual(selection, tuple(p for p in all_paths if language_hint(p, LANGUAGES) == "en"))
        saved = self.root/"saved.json"
        write(saved, {"Hello": "Salut", "Wait": "Attends", "Exit": "Sortir"})
        with patch("bgt.model_run", side_effect=AssertionError("unexpected translation")):
            for path in (rom, rom.parent, folder):
                settings = Settings(path, game=ROMFS_FOLDER, output=ROMFS, selection=selection,
                                    reuse=saved, field="line", column="words")
                info = execute(settings, base=self.work)
                self.assertEqual((info["count"], info["files"]), (3, 5))
                self.assertEqual(info["formats"], ["CSV", "JSON", "MSBT", "TSV", "TXT"])
                result = execute(settings, "export", base=self.work)
                root = result["output"]/"export/Bad Game Translator/romfs"
                output = root/"Data/Loc/en-US"
                self.assertEqual((output/"lines.txt").read_bytes(), b"Salut {actor}\r\n")
                self.assertEqual(read(output/"menu.json"), {"id":"keep", "line":"Salut"})
                self.assertEqual((output/"a.csv").read_bytes(), b"id,words\r\n1,Sortir\r\n")
                self.assertEqual((output/"b.tsv").read_bytes(), b"id\twords\n2\tAttends\n")
                self.assertEqual(next(messages(output/"demo.MSBT"))["parts"], ["Salut", tag, "Attends"])
                self.assertEqual({p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()},
                                 set(info["paths"]))
        self.assertEqual(before, {p: p.read_bytes() for p in rom.rglob("*") if p.is_file()})

    def test_manual_romfs_only(self):
        path = self.root/"demo.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("romfs/demo.msbt", sample_msbt(["Go"]))
        self.assertRaises(ValueError, discover_romfs, path)
        for suffix in (".nds", ".nsp", ".xci"):
            image = self.root/("test"+suffix)
            image.write_bytes(b"Simple text")
            self.assertRaises(ValueError, execute, Settings(image), base=self.work)

    def test_romfs_selection_limits(self):
        folder = self.root/"romfs/fr"
        folder.mkdir(parents=True)
        (folder/"part.txt").write_text("Hello")
        (folder/"keys.txt").write_text("Ignored")
        (folder.parent/"other.txt").write_text("Ignored")
        for pick in ((), ("fr/part.txt",)*2, ("../part.txt",), ("other.txt",), ("fr/keys.txt",),
                     ("fr/part.bin",), ("fr/missing.txt",), ("fr/part.txt", "fr/PART.txt")):
            self.assertRaises(ValueError, load_selection, folder, pick, "text", "text")
        with patch("romfs.MAX_TOTAL", 4):
            self.assertRaises(ValueError, load_selection, folder, ("fr/part.txt",), "text", "text")
        with patch("romfs.MAX_FILES", 1):
            self.assertRaises(ValueError, discover_romfs, folder.parent)
        with patch("romfs.linked", side_effect=lambda p: p.name == "part.txt"):
            self.assertRaises(ValueError, load_selection, folder, ("fr/part.txt",), "text", "text")
        (folder/"part.txt").write_bytes(bytes(80))
        settings = Settings(folder, game=ROMFS_FOLDER, output=ROMFS, selection=("fr/part.txt",))
        with self.assertRaisesRegex(ValueError, "fr/part.txt"):
            execute(settings, base=self.work)

    def test_select_one_game_at_a_time(self):
        for game in ("first", "second"):
            directory = self.root/game/"romfs"
            directory.mkdir(parents=True)
            (directory/"en.txt").write_text("Welcome")
        with self.assertRaisesRegex(ValueError, "RomFS imbriqué"):
            discover_romfs(self.root)
        self.assertEqual(discover_romfs(self.root/"first"), ("en.txt",))

    def test_romfs_hints(self):
        for name, lang in [("English/menu.txt", "en"), ("data/fr-CA/ui.msbt", "fr"),
                           ("UI/de-DE/select.csv", "de"), ("lang/USen/file.json", "en"),
                           ("text/menu.pt_BR.json", "pt"), ("JPN/item.msbt", "ja"),
                           ("strings/dialog_FR.txt", "fr"), ("strings/tips_es_MX.tsv", "es"),
                           ("Data/unknown/notes.txt", None)]:
            self.assertEqual(language_hint(name, LANGUAGES), lang, name)

    def test_escapes(self):
        original = r" Hi ${hero} %1$s %03d <b>[red] \V[42] {name} $coin "
        self.assertEqual(segment(original, str.upper), original.replace("Hi", "HI"))
        self.assertRaises(ValueError, segment, "Hi", lambda _: "Hi {x}")
        self.assertEqual(segment("{n, plural, one {leaf}}", str.upper), "{n, plural, one {leaf}}")

    def test_route(self):
        for dst in LANGUAGES:
            langs = route("fr", dst, 100, "chaos")
            self.assertEqual(set(langs), set(LANGUAGES))
            self.assertEqual(langs[-1], dst)
            self.assertNotEqual(langs[0], "fr")
        self.assertEqual(route("ja", "pt", 1, "standard"), ["pt"])
        self.assertRaises(ValueError, route, "en", "xx", 100, "chaos")

    def test_seed_controls_variants(self):
        opts = ("fr", "fr", 4)
        self.assertEqual(route(*opts, "chaos"), route(*opts, "chaos", 42))
        self.assertEqual(route(*opts, "chaos", 85173), ["ast", "oc", "en", "fr"])
        self.assertEqual(route(*opts, "chaos", 104729), ["az", "jv", "en", "fr"])
        self.assertEqual(route(*opts, "standard", 7), route(*opts, "standard", 89))
        for seed in (-1, SEED_LIMIT, False, "45"):
            self.assertRaises(ValueError, route, *opts, "chaos", seed)
        self.assertTrue(valid_seed(0) and valid_seed(SEED_LIMIT-1))
        with patch("bgt.secrets.randbelow", side_effect=[42, 17, 81]):
            self.assertEqual(new_seed(17), 81)

    def test_local_seed_restored_without_personal_data(self):
        p = self.root/"lines.txt"
        p.write_text("Go")
        s = Settings(p)
        seen = []

        def fake(settings, *args):
            seen.append(settings.seed)
            return {"Go": "Va"}, {"seed": settings.seed}

        with patch("bgt.model_run", side_effect=fake), patch("bgt.new_seed", return_value=12345):
            execute(s, base=self.work)
            self.assertFalse(self.work.exists())
            preview = execute(s, "preview", base=self.work)
            self.assertEqual(preview["seed"], 12345)
            self.assertEqual(last_seed(self.work), 12345)
            result = execute(s, "export", base=self.work)
            self.assertEqual(read(result["output"]/"bilan.json")["stats"]["seed"], 12345)
            execute(Settings(p, seed=888), "preview", base=self.work)
            execute(Settings(p, mode="standard", seed=1), "preview", base=self.work)
            execute(Settings(p, steps=1, seed=2), "preview", base=self.work)
            self.assertEqual(seen, [12345, 12345, 888, 42, 42])
            self.assertEqual(read(self.work/"chaos-seed.json"), 888)
            self.assertRaises(ValueError, execute, Settings(p, seed=-1), "export", base=self.work)

    def test_job_cache_separation(self):
        metadata = dict(languages=["es", "fr"], mode="chaos", preview=False)
        jobs = self.work/"jobs"
        a, ma = job_identity(jobs, metadata, 11)
        b, mb = job_identity(jobs, metadata, 23)
        self.assertNotEqual(a, b)
        self.assertNotEqual(a, job_identity(jobs, dict(metadata, preview=True), 11)[0])
        self.assertEqual((ma["seed"], mb["seed"]), (11, 23))

    def test_zip_zst(self):
        p = self.root/"data.zip"
        raw = b"\xef\xbb\xbfGo\r\nNow"
        with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("a/en.txt", raw)
            z.writestr("unused.bin", b"ignore")
            z.writestr("keys.txt", b"ignore")
        out = self.run_export(p, "TXT", {"Go": "Va", "Now": "Ici"})
        self.assertEqual((out/"patch/a/en.txt").read_bytes(), b"\xef\xbb\xbfVa\r\nIci")
        self.assertEqual(len(list(out.rglob("*.txt"))), 1)
        p = self.root/"en.txt.zst"
        p.write_bytes(zstandard.ZstdCompressor().compress(raw))
        out = self.run_export(p, "TXT", {"Go": "Va", "Now": "Ici"})
        self.assertTrue((out/"patch/en.txt").exists())

    def test_paths_and_limits(self):
        for name in ("../a", "/x", "c:/a", "x\\y", "CON.txt", "a:x", "x/../y", "x. ", "a//b"):
            self.assertRaises(ValueError, safe_name, name)
        p = self.root/"input.zip"
        for names in [("../a.txt",), ("b.txt", "B.TXT"), ("dummy",)]:
            with zipfile.ZipFile(p, "w") as z:
                for n in names:
                    info = zipfile.ZipInfo(n)
                    if n == "dummy":
                        info.external_attr = (stat.S_IFLNK | 0o777) << 16
                    z.writestr(info, "a")
            with self.assertRaises(ValueError), source(p, TEXT):
                self.fail("source acceptée")
        sink = Sink(self.root, TEXT)
        self.assertRaises(ValueError, sink.add, "a.txt", 1 << 30, lambda: self.fail())
        self.assertRaises(ValueError, execute, Settings(self.root), base=self.work)
        with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("huge.txt", b"a"*200000)
        self.assertRaises(ValueError, execute, Settings(p), base=self.work)

    def test_export_pairing(self):
        p = self.root/"en.txt"
        p.write_text("Go")
        with self.assertRaises(ValueError):
            self.run_export(p, "TXT", {"Different": "Va"})
        a = self.run_export(p, "TXT", {"Go": "Va"})
        b = self.run_export(p, "TXT", {"Go": "Va"})
        self.assertNotEqual(a, b)
        self.assertEqual((a/"patch/en.txt").read_text(), "Va")

    def test_invented_tag(self):
        p = self.root/"lines.txt"
        p.write_text("Go {n}\nStop", encoding="utf8")
        generated = {"Go": "Va <bad>", "Stop": "Halte"}
        with patch("bgt.model_run", return_value=(generated, {})):
            result = execute(Settings(p), "export", base=self.work)
        out = result["output"]
        self.assertEqual(read(out/"bilan.json")["stats"]["segments_conserves"], ["Go"])
        self.assertEqual((out/"export/patch/lines.txt").read_text(), "Go {n}\nHalte")

    def test_model_file_verification(self):
        self.assertEqual(len(MODEL_FILES), 7)
        self.assertEqual(len(MODEL_REVISION), 40)
        self.assertEqual(MODEL_SHA, MODEL_FILES["pytorch_model.bin"])
        model = self.root/"model"
        model.mkdir()
        contents = {name: ("fictif-"+name).encode() for name in MODEL_FILES}
        digests = {name: sha256(data).hexdigest() for name, data in contents.items()}
        for name, data in contents.items():
            (model/name).write_bytes(data)
        (model/"revision.txt").write_text("revision-fictive", encoding="ascii")
        with patch("bgt.MODEL_FILES", digests), patch("bgt.MODEL_REVISION", "revision-fictive"):
            verify_model_files(model)
            (model/"config.json").write_bytes(b"modifie")
            with self.assertRaisesRegex(ValueError, "config.json"):
                verify_model_files(model)
            (model/"config.json").write_bytes(contents["config.json"])
            (model/"extra.txt").write_text("extra")
            with self.assertRaisesRegex(ValueError, "absents ou inattendus"):
                verify_model_files(model)
            (model/"extra.txt").unlink()
            (model/"revision.txt").write_text("autre", encoding="ascii")
            with self.assertRaisesRegex(ValueError, "Révision"):
                verify_model_files(model)
