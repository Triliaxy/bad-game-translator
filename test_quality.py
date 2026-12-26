"""Synthetic examples for the preview and the resumable translation pipeline."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bgt import Settings, execute, job_identity, process, quality_job, read, write
from quality import (Neighbors, checked_batch, examples, label_candidate, looping,
                     short_text, similar_label)
from test_sarc import fixture, sample_msbt
from ui_text import progress_text


class PreviewQuality(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_short_text_guards(self):
        for text in ("OK", "Relancer ?", "Boîte à outils", "保存", "行く？"):
            self.assertTrue(short_text(text))
        for text in ("21", "!", "Un livre que je retrouve", "光"*13):
            self.assertFalse(short_text(text))
        for value in ("MENU !", "Le menu", "Menü", "menu..."):
            self.assertTrue(similar_label("Menu", value))
        self.assertFalse(similar_label("Menu", "Sommaire"))
        for bad in ("Fermer la porte", "Ne pas ouvrir", "Porte 2", "<ok>", "a\nb", ""):
            self.assertFalse(label_candidate("Ouvrir la porte", bad, "fr"), bad)
        self.assertFalse(label_candidate("Go left", "Go right", "en"))
        self.assertTrue(label_candidate("No", "Nein"))
        self.assertTrue(label_candidate("Buy 15", "Spend 15"))
        self.assertFalse(label_candidate("Buy 15", "Spend 1 5"))
        self.assertFalse(label_candidate("Bonus + 10%", "Gain 10%"))

    def test_short_retry_only_on_last_pass_and_resume(self):
        calls = []

        def translate(lines, src, dst, limit, **kwargs):
            if kwargs.get("alternatives"):
                calls.append((lines, src, dst))
                return [["Menu", "Le menu", "Carte 4", "Buffet"]]
            words = {"Menu": "List", "List": "Menu", "Soupe": "Soup", "Soup": "Bouillon"}
            return [words[t] for t in lines], 0, set()

        for _ in range(2):
            status = {}
            result = process(self.root, ["Menu", "Soupe"], ["en", "fr"], translate,
                             lambda _: None, status, contexts=["", ""], progress=lambda _: None,
                             short_labels=True)
            self.assertEqual(result, ["Buffet", "Bouillon"])
            self.assertEqual(status["short_retries"], 1)
        self.assertEqual(calls, [(["List"], "en", "fr")])

    def test_short_preview_and_saved_dictionary(self):
        from dataclasses import replace
        p = self.root/"lines.txt"
        p.write_text("Oui\nNon\nSac {name}\nLe jardin est enfin ouvert.")
        base = self.root/"work"
        s = Settings(p)
        with patch("bgt.model_run", side_effect=lambda s, texts, *args: ({t: t for t in texts}, {})):
            standard = execute(s, "preview", base=base)
            preview = execute(s, "preview", base=base, short_preview=True)
            full = execute(s, "export", base=base)
            direct = execute(replace(s, steps=1), "export", base=base)
        self.assertEqual(standard["samples"][0][0], "Le jardin est enfin ouvert.")
        self.assertEqual(preview["short_count"], 3)
        self.assertEqual(preview["samples"], [("Oui", "D'accord"), ("Non", "Pas question"), ("Sac", "Sac")])
        self.assertEqual(full["stats"]["short"], dict(total=3, changed=2, similar=1))
        self.assertIn("Sac {name}", (full["output"]/"export/patch/lines.txt").read_text("utf8"))
        self.assertEqual(read(direct["output"]/"traductions.json")["Non"], "Non")
        saved = direct["output"]/"traductions.json"
        copied = execute(replace(s, reuse=saved), "export", base=base)
        self.assertEqual(read(copied["output"]/"traductions.json"), read(saved))

    def test_short_texts_in_mixed_romfs(self):
        from bgt import ROMFS
        from formats import messages
        from romfs import ROMFS_FOLDER
        from test_sarc import Archive, control, literal
        root = self.root/"romfs"
        root.mkdir()
        tag = control(3, 5, bytes(4))
        binary = sample_msbt(["Oui\nNon", tag, "\ue001 Retour"])
        files = {"hint.txt": b"Oui {user}", "menu.json": b'{"id":"Oui","text":"Non"}',
                 "buttons.csv": b"id,text\n1,Retour\n", "labels.tsv": b"id\ttext\n2\tOK\n",
                 "list.msbt": binary, "group.szs": literal(fixture([("sub/list.msbt", binary)]))}
        for name, data in files.items():
            (root/name).write_bytes(data)
        settings = Settings(root, game=ROMFS_FOLDER, fmt="Auto", output=ROMFS, selection=tuple(files))
        with patch("bgt.model_run", side_effect=lambda s, texts, *args: ({t:t for t in texts}, {})):
            result = execute(settings, "export", base=self.root/"work")
        out = result["output"]/"export/Bad Game Translator/romfs"
        self.assertEqual(result["stats"]["short"]["changed"], 4)
        self.assertEqual((out/"hint.txt").read_text("utf8"), "D'accord {user}")
        self.assertEqual(read(out/"menu.json"), dict(id="Oui", text="Pas question"))
        self.assertIn("1,Recul", (out/"buttons.csv").read_text("utf8"))
        self.assertIn("2\tÇa roule", (out/"labels.tsv").read_text("utf8"))
        archive = Archive.read((out/"group.szs").read_bytes())
        for data in ((out/"list.msbt").read_bytes(), next(iter(archive.messages()))[1]):
            row = next(iter(messages(Path("list.msbt"), data)))
            self.assertEqual(row["parts"], ["D'accord\nPas question", tag, "\ue001 Recul"])
        for name, data in files.items():
            self.assertEqual((root/name).read_bytes(), data)

    def test_examples(self):
        labels = ["Menu", "Level", "Quick save!"]
        lines = ["A small lantern lights the tunnel.", "Who left the door open?",
                 "No one saw the owl arrive!"]
        self.assertEqual(examples(labels + [lines[0]] + lines), (lines, True))
        self.assertEqual(examples(labels + lines[:1]), (lines[:1], True))
        self.assertEqual(examples(["Menu"]), (["Menu"], False))
        self.assertTrue(examples(["小さな船が川を渡ります。"])[1])
        self.assertFalse(examples(["A line without punctuation"])[1])

    def test_preview_uses_real_source_and_preserves_full_export(self):
        p = self.root/"input.txt"
        lines = ["Menu", "Sky", "Exit", "A large ship is waiting outside.",
                 "How far is the lighthouse?", "Look at the blue horizon!", "OK"]
        p.write_text("\n".join(lines))
        calls = []

        def fake(s, texts, jobs, notify, paused, preview, contexts):
            calls.append((texts, contexts))
            return {t: t.upper() for t in texts}, {}

        with patch("bgt.model_run", side_effect=fake):
            inspect, preview, output = [execute(Settings(p), action, base=self.root/"work")
                                        for action in ("inspect", "preview", "export")]
        self.assertTrue(inspect["complete_samples"])
        self.assertEqual(inspect["samples"], [(t, "") for t in lines[3:6]])
        self.assertEqual(preview["samples"], [(t, t.upper()) for t in lines[3:6]])
        self.assertEqual(preview["samples"], output["samples"])
        self.assertEqual(calls[0][0], lines[3:6])
        self.assertEqual(calls[1][0], lines)
        self.assertEqual(calls[1][1][1], "Menu · Exit")
        self.assertEqual(read(output["output"]/"traductions.json")["OK"], "Ça roule")

    def test_context_isolated_and_variables_excluded(self):
        folder = self.root/"source"
        folder.mkdir()
        (folder/"a.txt").write_text("Open {player}\nWindow")
        (folder/"b.txt").write_text("Forest\nWalk")
        with patch("bgt.model_run", return_value=(
                dict(Open="Ouvrir", Window="Fenêtre", Forest="Forêt", Walk="Marcher"), {})) as model:
            out = execute(Settings(folder), "export", base=self.root/"work")
        args = model.call_args.args
        hints = dict(zip(args[1], args[-1], strict=True))
        self.assertEqual(hints, dict(Open="Window", Window="Open", Forest="Walk", Walk="Forest"))
        self.assertIn("{player}", (out["output"]/"export/patch/a.txt").read_text("utf8"))

    def test_context_resets_for_each_packed_file(self):
        p = self.root/"packed.sarc"
        p.write_bytes(fixture([("a.msbt", sample_msbt(["North"])),
                               ("b.msbt", sample_msbt(["South"]))]))
        with patch("bgt.model_run", return_value=({"North":"Up", "South":"Down"}, {})) as model:
            execute(Settings(p, fmt="MSBT"), "preview", base=self.root/"work")
        self.assertEqual(model.call_args.args[-1], ["", ""])
        n = Neighbors()
        n.add("Open")
        n.add("Door")
        n.reset()
        n.add("Open")
        n.add("Chest")
        self.assertEqual(n.for_texts(["Open"]), ["Door"])

    def test_loops(self):
        for bad in ["echo! Echo, echo echo", "Tap the little bell." * 2,
                    "ab" * 7, "é" * 9, "小鳥が鳴く" * 4, "in the orchard " * 9,
                    "et voilà, " * 5, "ＡＢ" * 10]:
            self.assertTrue(looping(bad), bad)
        for good in ["Ha ha ha!", "Very, very nice.", "No! No!", "やった！", "Go on and on."]:
            self.assertFalse(looping(good), good)

    def test_targeted_retry_no_relative_limit(self):
        long = "A large flock of birds just flew over the old village by the river."
        calls = []

        def translate(lines, src, dst, limit, attempt, context):
            self.assertEqual(limit, 96)
            calls.append((lines, attempt, context))
            if attempt == 0:
                return [long, "tick " * 8, "", "incomplete"], 0, {3}
            return ["fixed"] * len(lines), 0, set()

        out = checked_batch(translate, ["A", "B", "C", "D"], ["en"] * 4, "es", 96, ["hint"] * 4)
        self.assertEqual(calls[1:], [(["B", "C", "D"], 1, None)])
        self.assertEqual(out["values"], [long, "fixed", "fixed", "fixed"])
        self.assertEqual((out["attempts"], out["loops"], out["capped"], out["empty"]), (3, 1, 1, 1))

    def test_resume_uses_true_language_for_failed_rows(self):
        calls = []

        def translate(lines, src, dst, limit, attempt, context):
            calls.append((src, dst, lines, attempt, context))
            values = [("sing " * 7 if x == "Star" and dst == "de" else x + dst) for x in lines]
            return values, 0, set()

        def run(folder, stop=lambda: False):
            folder.mkdir(exist_ok=True)
            status = dict(dernier_point=0)
            output = process(folder, ["Star", "Moon"], ["de", "es"], translate, lambda _: None,
                             status, source="en", contexts=["Moon", "Star"],
                             paused=stop, progress=lambda s: None)
            return output, status

        baseline, status = run(self.root/"baseline")
        self.assertEqual(baseline, ["Stares", "Moondees"])
        self.assertEqual((status["replis"], status["tentatives"], status["boucles"]), (1, 3, 4))
        folder = self.root/"saved"
        with self.assertRaises(InterruptedError):
            run(folder, (folder/"001-de/000.json").exists)
        calls.clear()
        actual, stats = run(folder)
        self.assertEqual(actual, baseline)
        self.assertEqual(stats["hors_cible"], 0)
        self.assertEqual(calls, [("en", "es", ["Star"], 0, None),
                                 ("de", "es", ["Moonde"], 0, None)])
        self.assertEqual(stats["replis"], 1)

    def test_final_failure_keeps_previous_translation(self):
        def translate(lines, src, dst, limit, **kwargs):
            return ["lumière" if dst == "fr" else ""], 0, set()

        status = {}
        result = process(self.root, ["light"], ["fr", "it"], translate, lambda _: None,
                         status, source="en", contexts=[""], progress=lambda s: None)
        self.assertEqual(result, ["lumière"])
        self.assertEqual(status["hors_cible"], 1)

    def test_cache_identity_and_legacy_prefix(self):
        metadata = dict(preview=False, languages=["en", "de"], count=2)
        old, manifest = job_identity(self.root, metadata, 15)
        (old/"001-en").mkdir(parents=True)
        write(old/"manifest.json", manifest)
        write(old/"progression.json", dict(dernier_point=2))
        write(old/"001-en/000.json", dict(ids=[0, 1], values=["fly " * 10, "Sky"], capped=0, retries=0))
        original = (old/"001-en/000.json").read_bytes()
        with quality_job(self.root, metadata, 15, ["", ""]) as (job, legacy, inherited):
            self.assertEqual((legacy, inherited), (old, 2))
            self.assertNotEqual(job, old)
            calls = []

            def translate(lines, src, dst, limit, **kwargs):
                calls.append((lines, src, dst))
                return lines, 0, set()

            result = process(job, ["Vol", "Ciel"], ["en", "de"], translate, lambda _: None,
                             {}, legacy=legacy, inherited=inherited, contexts=["", ""], progress=lambda s: None)
            self.assertEqual(result, ["Vol", "Sky"])
            self.assertEqual(calls, [(["Vol"], "fr", "de"), (["Sky"], "en", "de")])
        self.assertEqual((old/"001-en/000.json").read_bytes(), original)
        write(old/"progression.json", dict(dernier_point=4))
        with quality_job(self.root, metadata, 15, ["", ""]) as (same, _, inherited):
            self.assertEqual((same, inherited), (job, 2))
        with quality_job(self.root, metadata, 15, ["Hint", ""]) as (other, _, _):
            self.assertNotEqual(other, job)
        preview = dict(metadata, preview=True)
        folder, saved = job_identity(self.root, preview, 15)
        folder.mkdir()
        write(folder/"manifest.json", saved)
        write(folder/"progression.json", dict(dernier_point=4))
        with quality_job(self.root, preview, 15, ["", ""]) as (fresh, legacy, inherited):
            self.assertNotEqual(fresh, folder)
            self.assertEqual((legacy, inherited), (None, 0))

    def test_bilingual_progress(self):
        message = "Boucles 2 · Réessais 3 · Replis 1"
        self.assertEqual(progress_text("fr", message), message)
        self.assertEqual(progress_text("en", message), "Loops 2 · Retries 3 · Fallbacks 1")
