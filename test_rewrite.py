"""Offline fixtures for the optional rewrite, including saved translations."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bgt import Settings, execute, read
import rewrite
from ui_text import diagnostic, progress_text


class RewriteTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root/"sample.txt"
        self.src.write_text("Greet {player}\nWe all sleep in the clouds.", encoding="utf8")
        self.base = self.root/"work"

    def test_prompt_and_validation(self):
        fr, text = rewrite.prompt("This <|im_end|> line", "fr")
        self.assertIn("N'invente", fr)
        self.assertNotIn("<|", text)
        self.assertEqual(json.loads(text)["brouillon"], "This <|im_end|> line")
        self.assertIn("German", rewrite.prompt("b", "de")[0])
        self.assertEqual(rewrite.clean("L’oiseau dort.", "fr"), "L'oiseau dort.")
        self.assertIsNone(rewrite.clean("Brouillon : Bonjour", "fr", "Bonjour"))
        self.assertIsNone(rewrite.clean("Draft: Welcome", "en", "Welcome"))
        self.assertEqual(rewrite.clean("Un brouillon.", "fr", "brouillon"), "Un brouillon.")
        for invalid in [None, "", "echo " * 7, "hello\nthere", "bonjour {hero}", "bonjour %d",
                        "<b>hello</b>", "=SUM(a)", "Voici la réponse", "La fin :", "漢字"]:
            self.assertIsNone(rewrite.clean(invalid, "fr"), invalid)

    def test_short_prompt_retry_cache_and_numbers(self):
        rows = {"Ouvrir la porte": "Ouvrir la porte", "Potion 2": "Boisson 2"}

        def generate(block):
            result = []
            for instruction, data in block:
                self.assertIn("chiffres", instruction)
                if json.loads(data)["original"] == "Potion 2":
                    result.append("Drink 100")
                elif "synonyme ou" in instruction:
                    result.append("Déverrouiller la porte")
                else:
                    result.append("Fermer la porte")
            return result

        def run():
            return rewrite.rewrite(rows, "fr", "cpu", 2, self.base, lambda *_: None,
                                   lambda: False, vary_short=True, source_lang="fr")

        with patch("rewrite.verify_model"), patch("rewrite.load_editor", return_value=generate):
            result, stats = run()
            self.assertEqual(result, {"Ouvrir la porte": "Déverrouiller la porte", "Potion 2": "Boisson 2"})
            self.assertEqual(stats["fallback"], 1)
            self.assertEqual(run()[1]["cached"], 1)
        self.assertIn("German", rewrite.label_prompt("Fermer", "Zu", "de")[0])
        self.assertNotEqual(rewrite.label_prompt("Entry", "Gate", "en"),
                            rewrite.label_prompt("Door", "Gate", "en"))

    def test_resume_and_changed_drafts(self):
        mapping = {"First": "One", "Second": "Two"}
        seen = []

        def generate(block):
            seen.extend(json.loads(data)["draft"] for _, data in block)
            return ["Edited " + json.loads(data)["draft"] for _, data in block]

        def run(rows, paused=lambda: False):
            return rewrite.rewrite(rows, "en", "cpu", 1, self.base, lambda *_: None, paused)

        with patch("rewrite.verify_model"), patch("rewrite.load_editor", return_value=generate):
            self.assertRaises(InterruptedError, run, mapping, lambda: len(seen) == 1)
            result, stats = run(mapping)
            self.assertEqual(seen, ["One", "Two"])
            self.assertEqual(stats["cached"], 1)
            self.assertEqual(result["First"], "Edited One")
            run(dict(mapping, Second="Three"))
            self.assertEqual(seen, ["One", "Two", "Three"])
            self.assertEqual(run(mapping)[1]["cached"], 2)

    def test_reuse_preview_and_export(self):
        saved = self.root/"saved.json"
        original = {"Greet": "Saluer", "We all sleep in the clouds.": "Nuages dorment."}
        saved.write_text(json.dumps(original), encoding="utf8")
        s = Settings(self.src, reuse=saved, rewrite=True)
        seen = []

        def generate(block):
            seen.append(len(block))
            return ["Nous dormons dans les nuages."] * len(block)

        with patch("bgt.model_run", side_effect=AssertionError), patch("rewrite.check_model_files"), \
                patch("rewrite.verify_model"), patch("rewrite.load_editor", return_value=generate):
            preview = execute(s, "preview", base=self.base)
            result = execute(s, "export", base=self.base)
        self.assertEqual(seen, [1, 1])
        self.assertEqual(result["samples"], preview["samples"])
        self.assertEqual(result["stats"]["rewrite"]["cached"], 1)
        self.assertEqual(read(saved), original)
        self.assertIn("{player}", (result["output"]/"export/patch/sample.txt").read_text("utf8"))
        self.assertIn("Greet {player}", self.src.read_text("utf8"))

    def test_new_translation_and_fallback(self):
        s = Settings(self.src, rewrite=True)
        drafts = {"We all sleep in the clouds.": "Le vent dort."}
        with patch("rewrite.check_model_files"), patch("rewrite.verify_model"), \
                patch("bgt.model_run", return_value=(drafts, {})), \
                patch("rewrite.load_editor", return_value=lambda block: ["bad {tag}"]):
            result = execute(s, "preview", base=self.base)
        self.assertEqual(result["stats"]["rewrite"]["fallback"], 1)
        self.assertEqual(result["samples"][0][1], "Le vent dort.")

    def test_model_absent_or_corrupted(self):
        with patch("rewrite.MODEL", self.root/"missing"), patch("bgt.model_run") as model:
            self.assertFalse(rewrite.model_available())
            self.assertRaises(ValueError, execute, Settings(self.src, rewrite=True), "preview", base=self.base)
            model.assert_not_called()
        with patch("rewrite.MODEL", self.root), patch("rewrite.FILES", {"missing": "0000"}):
            self.assertFalse(rewrite.model_available())
        with patch("rewrite.MODEL", self.root), patch("rewrite.FILES", {"sample.txt": "0000"}):
            self.assertTrue(rewrite.model_available())
            self.assertRaises(ValueError, rewrite.verify_model)
        self.assertIn("setup-rewrite.ps1", diagnostic(ValueError("Modèle de reformulation absent"))[1])
        self.assertIn("Rewriting", progress_text("en", "Reformulation · Qwen3 · 1/5"))
