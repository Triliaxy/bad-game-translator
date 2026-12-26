import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import redirect_stdout
from io import StringIO

from jobs import batch_seed, process, read


class FullTranslation(unittest.TestCase):
    def test_lost_name_keeps_previous_language_and_survives_resume(self):
        from glossary import Mask
        mask = Mask(["Alice"], ["Salut Alice", "Bonjour"])
        lines = [mask.protect("Salut Alice"), "Bonjour"]
        calls = []

        def translate(inputs, src, dst, limit, **kwargs):
            calls.append((src, dst))
            if dst == "de":
                return ["Hallo" for _ in inputs], 0, set()
            return [s.replace("Salut", "Coucou") for s in inputs], 0, set()

        with TemporaryDirectory() as tmp:
            args = Path(tmp), lines, ["de", "fr"], translate, lambda _: None
            for _ in range(2):
                status = {}
                result = process(*args, status, contexts=["", ""], name_mask=mask,
                                 progress=lambda _: None)
                self.assertEqual(status["name_skips"], 1)
                self.assertEqual(result, [mask.protect("Coucou Alice"), "Hallo"])
        self.assertCountEqual(calls, [("fr", "de"), ("fr", "fr"), ("de", "fr")])

    def test_each_pass_reports_original_order_and_retained_language(self):
        def translate(lines, src, dst, limit, **kwargs):
            return ["" if dst == "de" and s == "b" else s + dst for s in lines], 0, set()

        passes = []
        with TemporaryDirectory() as tmp:
            result = process(Path(tmp), ["long", "b"], ["de", "fr"], translate, lambda _: None,
                             {}, batch_size=1, contexts=["", ""], progress=lambda _: None,
                             on_pass=lambda rows, langs: passes.append((rows, langs)))
        self.assertEqual(passes, [(("longde", "b"), ("de", "fr")),
                                  (("longdefr", "bfr"), ("fr", "fr"))])
        self.assertEqual(result, list(passes[-1][0]))

    def test_varied_resume(self):
        import random
        rng = random.Random()

        def translate(lines, *args, **kwargs):
            return [text + str(rng.getrandbits(30)) for text in lines], 0, 0

        def run(folder, seed, stop=lambda: False):
            folder.mkdir(exist_ok=True)
            return process(folder, ["aa", "b", "ccc"], ["de", "fr"], translate, rng.seed,
                           {"dernier_point": 0}, batch_size=1, paused=stop,
                           progress=lambda s: None, base_seed=seed)

        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            baseline = run(path/"full", 85173)
            other = run(path/"other", 104729)
            self.assertTrue(all(x != y for x, y in zip(baseline, other)))
            checkpoint = path/"resume"/"001-de"/"001.json"
            self.assertRaises(InterruptedError, run, path/"resume", 85173, checkpoint.exists)
            self.assertEqual(run(path/"resume", 85173), baseline)
            self.assertEqual(batch_seed(42, 3, 10), 30052)
            self.assertNotEqual(batch_seed(7, 1, 10000), batch_seed(7, 2, 0))

    def test_resume_and_retries(self):
        originals = ["a" * i for i in range(401, 0, -1)]
        calls = []

        def fake(lines, src, dst, limit, retry=False):
            calls.append((src, dst))
            if len(calls) == 3:
                raise InterruptedError
            return [s + dst if retry or len(s) != 7 else "" for s in lines], 0, 0

        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            folder = Path(tmp)
            args = folder, originals, ["en", "fr"], fake, lambda _: None
            with self.assertRaises(InterruptedError):
                process(*args, {"dernier_point": 0})
            checkpoint = read(folder / "progression.json")["dernier_point"]
            self.assertEqual(checkpoint, 200)
            status = {"dernier_point": checkpoint}
            result = process(*args, status)
            self.assertEqual(len(calls), 9)  # 6 lots, 2 reprises de réponses vides, 1 arrêt
            self.assertEqual(result, [s + "enfr" for s in originals])
            self.assertEqual(status["traites"], 802)
            self.assertEqual(status["reprises_vides"], 2)
