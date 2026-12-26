"""Four independent lines translated and judged by the local Comedy engine."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import bgt
import comedy
from quality import Neighbors
from rewrite import check_model_files


EXAMPLES = {
    "fr": (
        "Il pleut des cordes et j’ai oublié mon parapluie.",
        "Pourquoi le chat dort-il dans le panier à linge ?",
        "Le prochain train pour Lyon partira de la voie six.",
        "Ajoutez une pincée de sel, puis laissez refroidir.",
    ),
    "en": (
        "It’s raining cats and dogs and I forgot my umbrella.",
        "Why is the cat sleeping in the laundry basket?",
        "The next train to London will leave from platform six.",
        "Add a pinch of salt, then leave it to cool.",
    ),
}


class Session:
    def __init__(self, lang, previous_seed=None):
        self.lang = lang
        self.texts = EXAMPLES[lang]
        # These examples are unrelated. Neither names nor context come from a project.
        self.settings = bgt.Settings(Path("."), src=lang, dst=lang, steps=5, candidates=5,
                                     mode="comedy", rewrite=True, seed=bgt.new_seed(previous_seed),
                                     batch=len(self.texts), memory="off", context=False)
        self.routes = [path for _, path, _ in comedy.plans(self.settings)]
        # Only the UI thread updates the history and the judge's decision.
        self.passes = []
        self.selected = 0
        self.audit = None

    def origins(self, row):
        """One output can win on several routes, or be a fallback."""
        decision = self.audit[self.texts[row]]
        if decision["fallback"]:
            return []
        finals = self.passes[self.settings.steps-1::self.settings.steps]
        return [i for i, (values, langs) in enumerate(finals, 1)
                if langs[row] == self.lang and values[row] == decision["selected"]]

    def run(self, notify, stopped, on_pass):
        check_model_files()
        # The route checkpoints and jury database live only for this run.
        with TemporaryDirectory(prefix="bgt-demo-") as tmp:
            settings = replace(self.settings, path=Path(tmp))
            _, stats = comedy.run(settings, self.texts, self.texts, Neighbors(), Path(tmp),
                                  notify, stopped, preview=True, on_pass=on_pass)
            return stats["audit"]
