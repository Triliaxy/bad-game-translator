from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import unittest
from unittest.mock import patch

import bgt
import comedy
import glossary
import hardware
import presets
from jobs import read
from quality import Neighbors


def silent(*args):
    pass


class ComedyTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.base = self.root/"local"
        self.path = self.root/"scene.txt"
        self.s = bgt.Settings(self.path, mode="comedy", seed=89, rewrite=True)

    def test_routes_unique_and_long(self):
        for lang in ("fr", "es", "en", "ja"):
            for n in (2, 3, 5, 10, 20, 50, 100):
                s = replace(self.s, src=lang, steps=n, candidates=8)
                routes = list(comedy.plans(s))
                self.assertEqual(routes, list(comedy.plans(s)))
                self.assertEqual(len({tuple(path) for _, path, _ in routes}), 8)
                for opts, path, beams in routes:
                    self.assertEqual(len(set(path)), n)
                    self.assertEqual(path[-1], "fr")
                    self.assertNotEqual(path[0], lang)
                    self.assertIn(beams, (1, 4))
        for malformed in (dict(steps=1), dict(memory="bad"), dict(weights=(7,)*5), dict(candidates=7)):
            self.assertRaises(ValueError, comedy.validate, replace(self.s, **malformed))

    def test_settings_share_no_text(self):
        for count in (1, 3, 5, 8):
            code = presets.encode(replace(self.s, candidates=count, memory="manual", context=False))
            self.assertNotIn("scene", code)
            parsed = presets.decode(code)
            self.assertEqual(parsed["candidates"], str(count))
            self.assertEqual(parsed["memory"], "manual")
            self.assertEqual(parsed["context"], "0")
            self.assertEqual(parsed["mode"], "comedy")
            self.assertRaises(ValueError, presets.decode, code.replace("-qwen3", ""))
            self.assertRaises(ValueError, presets.decode, code+"9")

    def test_interrupted_name_routes_do_not_save_partial_choices(self):
        samples = ["Je vois Alice.", "Alice part."]
        stopped = False

        def translate(s, inputs, *args, on_pass, **kwargs):
            nonlocal stopped
            stopped = s.steps == comedy.NAME_STEPS
            on_pass(inputs, [s.dst]*len(inputs))
            return {k: k for k in inputs}, dict(replis=0)

        with patch("bgt.model_run", side_effect=translate), patch("comedy.Jury.ask") as ask:
            with self.assertRaises(InterruptedError):
                comedy.run(self.s, samples, samples, Neighbors(), self.base, silent, lambda: stopped, True)
            ask.assert_not_called()
        self.assertTrue(stopped)
        self.assertFalse(glossary.location(self.base, self.s).exists())

    def test_saved_names_and_manual_modes_skip_longer_routes(self):
        lines = ["Je vois Alice.", "Alice rejoint Colin.", "Colin part."]
        path = glossary.location(self.base, self.s)
        locked = {"Alice": "Alice", "Colin": "Gaston"}
        glossary.save(path, locked)

        def translate(s, inputs, *args, on_pass, **kwargs):
            on_pass(inputs, [s.dst]*len(inputs))
            return {k: k for k in inputs}, dict(replis=0)

        for memory in ("auto", "manual", "off"):
            s = replace(self.s, memory=memory)
            with patch("bgt.model_run", side_effect=translate) as model, patch("rewrite.load_editor") as load:
                results, stats = comedy.run(s, lines, lines, Neighbors(), self.base, silent, lambda: False, True)
                self.assertEqual(model.call_count, s.candidates)
                self.assertEqual(stats["name_routes"], [])
                self.assertEqual(stats["extra_names"], 0)
                self.assertEqual(results[lines[1]], lines[1] if memory == "off" else "Alice rejoint Gaston.")
                load.assert_not_called()
                self.assertEqual(glossary.load(path), locked)

    def test_longer_routes_only_for_new_names(self):
        samples = ["Je vois Alice et Colin.", "Alice retrouve Colin."]
        glossary.save(glossary.location(self.base, self.s), {"Colin": "Gaston"})
        steps = comedy.NAME_STEPS
        extra = comedy.name_plans(self.s)
        self.assertEqual(steps, 8)
        self.assertEqual(len(extra), 3)
        self.assertEqual(extra, comedy.name_plans(self.s))
        self.assertEqual(len({tuple(path) for _, path, _ in extra}), 3)
        self.assertTrue(all(opts.mode == "chaos" and len(path) == steps and path[-1] == "fr"
                            for opts, path, beams in extra))
        for size, count in ((1, 0), (3, 1), (5, 3), (8, 3)):
            self.assertEqual(len(comedy.name_plans(replace(self.s, candidates=size))), count)
        for passes in (2, 5, 7, 8, 9, 100):
            settings = replace(self.s, steps=passes)
            self.assertEqual([len(path) for _, path, _ in comedy.name_plans(settings)],
                             [8, 8, 8] if passes < 8 else [])
            self.assertTrue(all(len(path) == passes for _, path, _ in comedy.plans(settings)))
        progress, history, seen = [], [], []

        def translate(s, inputs, root, notify, paused, preview, contexts, *, languages, on_pass, **kwargs):
            notify(0, "Test")
            if s.steps == steps:
                self.assertEqual(inputs, ["Alice"])
                self.assertIsNone(kwargs["name_mask"])
                # The last route missed the target language and cannot enter the jury.
                value, lang = ("Foreign", "de") if languages == extra[-1][1] else ("Aline", "fr")
                out = {"Alice": value}
            else:
                self.assertIsNotNone(kwargs["name_mask"])
                option = "Amélie" if len(history) < 2*self.s.steps else "Remplacée"
                out = {k: option if k == "Alice" else k for k in inputs}
                lang = "fr"
            for _ in languages:
                on_pass(tuple(out.values()), [lang]*len(out))
            notify(100, "Test")
            return out, dict(replis=0)

        def ask(prompt, requests, budget):
            self.assertEqual(prompt, comedy.NAME)
            seen.extend(requests)
            return ["Aline"]

        with patch("bgt.model_run", side_effect=translate), patch("comedy.Jury.ask", side_effect=ask):
            result, stats = comedy.run(self.s, samples, samples, Neighbors(), self.base,
                                       lambda p, m: progress.append(p), lambda: False, True,
                                       on_pass=lambda *args: history.append(args))
        self.assertEqual(len(history), self.s.candidates*self.s.steps)
        self.assertEqual(progress, sorted(progress))
        self.assertEqual(stats["extra_names"], 1)
        self.assertEqual(len(stats["routes"]), 5)
        self.assertEqual(len(stats["name_routes"]), 3)
        self.assertEqual([r["name"] for r in seen], ["Alice"])
        self.assertEqual(seen[0]["translations"], ["Amélie", "Aline"])
        self.assertEqual(result[samples[0]], "Je vois Aline et Gaston.")
        self.assertEqual(result[samples[1]], "Aline retrouve Gaston.")

    def test_verify_download_before_rename(self):
        from hashlib import sha256
        path = self.root/"weights.part"
        digest = sha256(b"ok").hexdigest()
        self.assertRaises(ValueError, bgt.check_download, path, digest)
        path.write_bytes(b"partial")
        self.assertRaises(ValueError, bgt.check_download, path, digest)
        path.write_bytes(b"ok")
        bgt.check_download(path, digest)

    def test_quality_checks(self):
        for broken in ("I said “hello.", "Stop {player}", "=SUM(A1)", "Go (here"):
            self.assertFalse(comedy.acceptable("A very different line of dialogue.", broken, "en", "en"))
        self.assertFalse(comedy.acceptable("Nous partons maintenant", "Je pars parce que", "fr", "fr"))
        self.assertTrue(comedy.acceptable("Le ciel est bleu.", "La pluie démissionne.", "fr", "fr"))

    def test_dictionary_project_and_tokens(self):
        path = glossary.location(self.base, self.s)
        self.assertNotEqual(path, glossary.location(self.base, replace(self.s, dst="en")))
        self.assertNotEqual(path, glossary.location(self.base, replace(self.s, path=self.root/"other")))
        names = {"Lina": "Mina", "Lina Rose": "Amélie"}
        glossary.save(path, names)
        self.assertEqual(names, glossary.load(path))
        mask = glossary.Mask(names, ["73100"])
        text = "Lina Rose et LINA voient Malina."
        coded = mask.protect(text)
        self.assertNotIn("73100", coded)
        self.assertEqual(mask.restore(coded, coded, names), "Amélie et Mina voient Malina.")
        self.assertIsNone(mask.restore(coded, "Tout va bien", names))
        self.assertIsNone(mask.restore(coded, coded+coded, names))
        for invalid in [{"X": "Y", "A": "y"}, {"T": "A", "A": "B"}, {"X": "{variable}"}, {"X": "\na"}]:
            self.assertRaises(ValueError, glossary.save, path, invalid)
        self.assertEqual(names, glossary.load(path))

    def test_detect_and_reset_neighbors(self):
        before = Neighbors()
        for text in ("Bonjour Alice", "Le chat voit Alice", "Merci"):
            before.add(text)
        self.assertEqual(before.before["Merci"], ("Bonjour Alice", "Le chat voit Alice"))
        before.reset()
        before.add("Suivant")
        self.assertFalse(before.before["Suivant"])
        self.assertEqual(list(glossary.discover(before.before)), ["Alice"])
        self.assertIn("Alice", glossary.discover(["Alice entre.", "Alice part."]))

    def test_ordinary_words_case_and_interjections(self):
        lines = ["LA REINE NE VEUT PAS DE VOUS !", "UN PAS DE PLUS ET VOUS ETES LA !",
                 "Ce flocon a fondu.", "Flocon tombe.", "Flocon arrive.", "Ouf !", "Ouf...",
                 "Avez-vous vu ALICE ?", "C'est Alice !", "Oh, Alice !"]
        rejected = set()
        detected = glossary.discover(lines, rejected=rejected)
        self.assertEqual(list(detected), ["Alice"])
        self.assertEqual(glossary.automatic({"Ouf": "Léo", "Flocon": "Fleur", "Zoé": "Zéphyr"},
                                           detected, rejected), {"Zoé": "Zéphyr"})
        self.assertEqual(glossary.discover(["Va voir Lina et Lina."]), {})
        self.assertEqual(glossary.discover(["YOU AND THE CAT", "THE CAT AND YOU"]), {})
        self.assertIn("Grand Pic", glossary.discover(["Le Grand Pic est ici.", "Je vois le Grand Pic."]))
        self.assertEqual(list(glossary.discover(["Je vois Alice M. !", "Alice M. dort.", "Viens Alice !"])),
                         ["Alice"])

    def test_one_alias_with_titles_elisions_and_numbers(self):
        lines = ["En 2019, Maître Colin voit Mamzelle Rose.", "L'ami d'Arthur rejoint Colin.",
                 "J'ai vu Rose et l’Arthur de 2018.", "Colin, Colin !"]
        names = {"Colin": "Gaston", "Rose": "Iris", "Arthur": "Henry"}
        self.assertEqual(set(glossary.discover(lines)), set(names))
        mask = glossary.Mask(names, lines)
        self.assertFalse({"2018", "2019"} & mask.decode.keys())
        self.assertEqual(mask.original(lines[0], names), "En 2019, Maître Gaston voit Mamzelle Iris.")
        self.assertEqual(mask.original(lines[1], names), "L'ami d'Henry rejoint Gaston.")
        self.assertEqual(mask.original(lines[2], names), "J'ai vu Iris et l’Henry de 2018.")
        self.assertEqual(mask.original(lines[3], names), "Gaston, Gaston !")
        self.assertFalse(mask.intact(mask.protect(lines[3]), mask.protect("Colin !")))
        self.assertFalse(mask.intact("Rien", mask.protect("Rose")))
        self.assertFalse(mask.intact(mask.protect("Colin"), mask.protect("Maître Colin")))
        marker = mask.protect("Colin")
        self.assertEqual(mask.restore(marker, "Voilà"+marker+"ici", names), "Voilà Gaston ici")
        self.assertEqual(mask.restore(marker, "「"+marker+"」", names), "「Gaston」")

    def test_legacy_dictionary_and_manual_title_override(self):
        text = "Maître Colin ne veut pas de la tarte."
        data = {"Colin": "Gaston", "Maître Colin": "Armand", "PAS": "Voilà", "LA": "Ici"}
        active = glossary.automatic(data, {"Colin": []})
        self.assertEqual(active, {"Colin": "Gaston"})
        self.assertEqual(glossary.Mask(active, [text]).original(text, active),
                         "Maître Gaston ne veut pas de la tarte.")
        self.assertEqual(glossary.Mask(data, [text]).original(text, data),
                         "Armand ne veut Voilà de Ici tarte.")

    def test_title_case_per_mention_and_unicode_name_spelling(self):
        names = {"Groß": "Gaston", "İpek": "Iris"}
        text = "Roi Groß, voici le roi Groß et İpek."
        mask = glossary.Mask(names, [text])
        coded = mask.protect(text)
        self.assertEqual(mask.original(text, names), "Roi Gaston, voici le roi Gaston et Iris.")
        self.assertEqual(mask.restore(coded, coded.replace("voici", "ici"), names, source=text),
                         "Roi Gaston, ici le roi Gaston et Iris.")

    def test_second_read_cannot_invent_a_winner_or_inflate_a_grade(self):
        class Fake:
            s = self.s

            def paused(self):
                return False

            def ask(self, instruction, requests, **kwargs):
                if instruction == comedy.GRADE_FR:
                    return ["H", "D", "S", "D", "D", "P"]
                assert instruction == comedy.CHECK_FR
                assert list(requests) == [dict(line=v) for v in lines[:5]]
                return ["X", "F", "P", "D", "not a vote"]

        lines = ["Cassé", "Maladroit", "Neutre", "Surprise", "Douteux", "Ordinaire"]
        choices = {str(i): [v] for i, v in enumerate(lines)}
        result, audit = comedy.select(Fake(), choices, {}, dict.fromkeys(choices, "Repli"), silent)
        self.assertEqual(result["0"], "Repli")
        self.assertEqual([audit[k]["options"][v[0]] for k, v in choices.items()], [0, 1, 2, 4, 2, 2])

    def test_alias_cannot_end_with_a_dangling_article(self):
        class Fake:
            s = self.s

            def ask(self, *args):
                return ["Copie de", "École à", "Voilà les amis", "Voyage dans la nuit", "Tarte à la crème"]

        terms = {"Alice": [], "Colin": [], "Lina": [], "Odile": [], "Mireille": []}
        choices = {"Alice": ["Aline"], "Colin": [], "Lina": [], "Odile": ["Voyage dans la nuit"], "Mireille": []}
        self.assertEqual(comedy.name_choices(Fake(), terms, choices, {}),
                         {"Alice": "Aline", "Mireille": "Tarte à la crème"})

    def test_jury_never_writes_or_accepts_an_inconsistent_vote(self):
        class Fake:
            s = replace(self.s, weights=(5, 5, 0, 4, 4))

            def paused(self):
                return False

            def ask(self, instruction, requests, **kwargs):
                if instruction == comedy.GRADE_FR:
                    return ["P", "P", "P", "X"]
                assert requests[0]["A"] == requests[1]["B"]
                assert requests[0]["previous"] == ["Bonjour !"]
                return self.vote

        jury = Fake()
        choices = {"Hello": ["Bonjour !"], "Test": ["Le roi dort.", "Le pain chante.", "Cassé"]}
        for vote, winner in [(["B", "A"], "Le pain chante."), (["B", "B"], "Le roi dort."),
                             (["texte", "A"], "Le roi dort.")]:
            jury.vote = vote
            result, _ = comedy.select(jury, choices, {"Test": ["Hello"]}, dict.fromkeys(choices), silent)
            self.assertEqual(result["Test"], winner)

    @patch("rewrite.verify_model")
    @patch("rewrite.load_editor")
    def test_cache_and_interrupt(self, editor, verify):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        s = replace(self.s, batch=1)
        def generate(rows, length):
            return ["D"] * len(rows)
        editor.return_value = generate
        jury = comedy.Jury(s, db, lambda: False)
        q = [{"line": "B"}, {"line": "B"}]
        self.assertEqual(jury.ask("g", q), ["D", "D"])
        jury = comedy.Jury(s, db, lambda: True)
        self.assertEqual(jury.ask("g", q), ["D", "D"])
        self.assertRaises(InterruptedError, jury.ask, "g2", q)
        self.assertEqual(verify.call_count, 1)

    @patch("rewrite.check_model_files")
    @patch("rewrite.verify_model")
    @patch("rewrite.load_editor")
    def test_preview_export_and_saved_terms(self, editor, verify, check):
        first = "Je vous présente Martin !"
        second = "Réveille-toi Martin !"
        self.path.write_text(first+"\n"+second+" {user}", encoding="utf8")

        def generate(rows, length):
            return [{comedy.NAME: "Gaston", comedy.GRADE_FR: "S", comedy.CHECK_FR: "D",
                     comedy.DUEL_FR: "N"}[r[0]] for r in rows]

        def translate(s, inputs, *args, **kwargs):
            result = {line: "Coucou 2019 !" if "2019" in line else "Rien" for line in inputs}
            kwargs["on_pass"](tuple(result.values()), ["fr"]*len(inputs))
            return result, dict(replis=0)
        editor.return_value = generate
        with patch("bgt.model_run", side_effect=translate) as model:
            preview = bgt.execute(self.s, "preview", base=self.base)
            self.assertEqual(preview["samples"][0][1], "Coucou Gaston !")
            path = glossary.location(self.base, self.s)
            self.assertEqual(glossary.load(path), {"Martin": "Gaston"})
            glossary.save(path, {"Martin": "Simon"})
            export = bgt.execute(self.s, "export", base=self.base)
            inspected = bgt.execute(replace(self.s, steps=1), "inspect", base=self.base)
            self.assertEqual(inspected["saved_seed"], self.s.seed)
            self.assertEqual(len(preview["stats"]["name_routes"]), 3)
            self.assertEqual(export["stats"]["name_routes"], [])
            self.assertEqual(model.call_count, 13)
            self.assertEqual((export["output"]/"export/patch/scene.txt").read_text("utf8"),
                             "Coucou Simon !\nCoucou Simon ! {user}")
            self.assertTrue(read(export["output"]/"variantes.json"))
            self.assertNotIn("audit", export["stats"])
            self.assertIn("Martin", self.path.read_text("utf8"))
            self.assertTrue(comedy.regenerate(self.s, "Martin", [], self.base, silent, lambda: False))
            self.assertEqual(glossary.load(path), {"Martin": "Gaston"})
            old = {"Martin": "Gaston", "LA": "Laure"}
            glossary.save(path, old)
            editor.return_value = lambda rows, length: ["-"] * len(rows)
            self.assertIsNone(comedy.regenerate(self.s, "Martin", [], self.base, silent, lambda: False))
            self.assertEqual(glossary.load(path), old)

    def test_hardware_recommendations(self):
        self.assertIn("32 GiB", hardware.advice(self.s, [], 16, "en"))
        self.assertIn("sous le seuil", hardware.advice(self.s, [["Test", 8]], 16, "fr"))
        self.assertIn("indisponible", hardware.advice(replace(self.s, device="2"), [], 32, "fr"))
        self.assertIn("4 GiB", hardware.advice(bgt.Settings(self.path), [], 8, "en"))
        self.assertEqual("", hardware.advice(replace(self.s, reuse=self.path, rewrite=False), [], 8, "fr"))
        self.assertIn("CPU", hardware.advice(replace(self.s, device="cpu"), [["fake", 16]], 24, "fr"))
        self.assertIn("25 traductions", hardware.advice(self.s, None, None, "fr"))
