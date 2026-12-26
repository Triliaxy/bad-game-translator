"""Local examples, context and loop checks shared by both translation modes."""
from collections import Counter
from difflib import SequenceMatcher
import re
import unicodedata


def _words(text):
    return re.findall(r"[^\W_]+", text.casefold())


def short_text(text):
    """Match small labels and brief replies, including scripts without word spaces."""
    if len(text) > 48 or not any(c.isalpha() for c in text):
        return False
    if any("\u3040" <= c <= "\u9fff" or "\u0e00" <= c <= "\u0eff" for c in text):
        return len(text) <= 12
    return len(_words(text)) <= 4


def label_key(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if c.isalnum())


def similar_label(source, value):
    def main_words(text):
        return label_key(re.sub(r"^(?:(?:the|a|an|le|la|les|un|une|des)\s+|l['’])", "", text, flags=re.I))
    a, b = main_words(source), main_words(value)
    if a == b:
        return True
    if min(len(a), len(b)) < 4 or abs(len(a)-len(b)) > 2:
        return False
    return SequenceMatcher(None, a, b).ratio() >= .85


# Reject clear reversals in short UI strings. These are conservative hints,
# not a general semantic check. Other languages still use structural checks.
_OPPOSITES = (
    ({"ouvrir", "ouvrez", "ouvre", "open", "unlock", "déverrouiller"},
     {"fermer", "fermez", "ferme", "close", "lock", "verrouiller"}),
    ({"monter", "montez", "haut", "up", "ascend"}, {"descendre", "descendez", "bas", "down", "descend"}),
    ({"gauche", "left"}, {"droite", "right"}),
    ({"acheter", "buy", "purchase"}, {"vendre", "sell"}),
    ({"activer", "enable", "on"}, {"désactiver", "disable", "off"}),
    ({"accepter", "confirmer", "oui", "yes", "confirm", "accept"},
     {"refuser", "annuler", "non", "no", "decline", "cancel"}),
)
_NEGATIVE = {"non", "pas", "jamais", "rien", "no", "not", "never", "nothing", "dont"}


def reversed_action(source, value):
    before, after = (set(_words(re.sub(r"['’]", "", t))) for t in (source, value))
    if bool(before & _NEGATIVE) != bool(after & _NEGATIVE):
        return True
    return any((before & left and after & right) or (before & right and after & left)
               for left, right in _OPPOSITES)


def label_candidate(source, value, language=None):
    """A fixed guard for menu items, independent of the source length."""
    def numbers(text):
        return [re.sub(r"\s+", "", n) for n in re.findall(r"(?:[+-]\s*)?\d+(?:\s*%)?", text)]
    return (0 < len(value) <= 80 and len(_words(value)) <= 7
            and any(c.isalpha() for c in value) and not looping(value)
            and not any(unicodedata.category(c).startswith("C") for c in value)
            and not re.search(r"[<>{}\[\]\\$\ufffd\u3000↕↔⇄♪]", value)
            and not value.startswith(("=", "+", "-", "@", "#"))
            and numbers(value) == numbers(source)
            and (language not in ("fr", "en") or not reversed_action(source, value)))


# Common opposite actions need to remain distinguishable after a round trip.
_ACTIONS = {
    "fr": {"oui": "D'accord", "non": "Pas question", "ok": "Ça roule",
           "confirmer": "Valider", "annuler": "Tant pis", "retour": "Recul",
           "quitter": "Sortir", "continuer": "Poursuivre", "réessayer": "Retenter",
           "sauvegarder": "Enregistrer", "charger": "Reprendre", "supprimer": "Effacer",
           "acheter": "Payer", "vendre": "Revendre", "accepter": "Approuver", "refuser": "Décliner",
           "ne pas acheter": "Garder mes sous", "monter": "Vers le haut", "descendre": "Vers le bas",
           "gauche": "Bâbord", "droite": "Tribord", "à gauche": "À bâbord", "à droite": "À tribord"},
    "en": {"yes": "You bet", "no": "No way", "ok": "All right",
           "confirm": "Accept", "cancel": "Never mind", "back": "Go back",
           "quit": "Leave", "continue": "Carry on", "retry": "Try again",
           "save": "Store", "load": "Restore", "delete": "Erase",
           "buy": "Purchase", "sell": "Trade in", "accept": "Agree", "decline": "Refuse",
           "do not buy": "Keep my cash", "up": "Upwards", "down": "Downwards",
           "left": "To the left", "right": "To the right"},
}


_MENU_FALLBACKS = {
    "fr": {"menu": "Sommaire", "options": "Réglages", "carte": "Plan",
           "inventaire": "Réserve", "armes": "Arsenal", "aide": "Coup de main"},
    "en": {"menu": "Directory", "options": "Settings", "map": "Atlas",
           "inventory": "Stash", "weapons": "Armory", "help": "Hints"},
}


def action_variant(text, language, draft):
    key = text.casefold()
    action = _ACTIONS.get(language, {}).get(key)
    if action:
        return action
    fallback = _MENU_FALLBACKS.get(language, {}).get(key)
    if fallback and (similar_label(text, draft) or not label_candidate(text, draft, language)):
        return fallback
    return None


def retry_labels(batch, originals, lines, sources, dst, translate, limit, language=None):
    """Ask the final decoder for alternatives to near-copies and unsafe labels."""
    groups = {}
    skipped = set(batch["kept"])
    for i, original in enumerate(originals):
        if (i not in skipped and short_text(original)
                and (similar_label(original, batch["values"][i])
                     or not label_candidate(original, batch["values"][i], language))):
            groups.setdefault(sources[i], []).append(i)
    for lang, ids in groups.items():
        # Beam search expands each input in memory. Keep the extra batches small.
        for start in range(0, len(ids), 6):
            block = ids[start:start+6]
            options = translate([lines[i] for i in block], lang, dst, limit, alternatives=True)
            for i, choices in zip(block, options, strict=True):
                for candidate in choices:
                    value = candidate.strip()
                    if label_candidate(originals[i], value, language) and not similar_label(originals[i], value):
                        batch["values"][i] = value
                        break
    batch["short_retries"] = sum(len(ids) for ids in groups.values())


def sentence(text):
    """Prefer complete sentences, including languages without word spaces."""
    letters = sum(c.isalpha() for c in text)
    words = _words(text)
    unspaced = any("\u3040" <= c <= "\u9fff" or "\u0e00" <= c <= "\u0eff" for c in text)
    return letters >= 8 and (len(words) >= 3 or unspaced)


def examples(texts):
    """Choose real source excerpts once, before running the model."""
    complete, prose, rest = [], [], []
    for text in dict.fromkeys(texts):
        if sentence(text):
            end = text.rstrip(" \"»”’')】」』")
            if end.endswith((".", "!", "?", "…", "。", "！", "？", "؟", "।")):
                complete.append(text)
            else:
                prose.append(text)
        else:
            rest.append(text)

    # Keep the samples readable in the wizard, without cutting any model input.
    def pick(group):
        def priority(text):
            words = _words(text)
            fragment = text[0].islower() or text.startswith(("…", "..."))
            return fragment, len(text) > 250, len(words) in (3, 4)
        return sorted(group, key=priority)[:3]

    if complete:
        return pick(complete), True
    if prose:
        return pick(prose), False
    return sorted(rest, key=lambda x: (-len(_words(x)), -len(x)))[:3], False


class Neighbors:
    """Collect at most two nearby strings, never crossing a file boundary."""
    def __init__(self):
        self.by_text = {}
        self.before = {}
        self.seen = set()
        self.reset()

    def reset(self):
        self.history = []
        self.previous = None
        self.fresh = False

    def add(self, text):
        prev = self.previous
        # One translation per distinct string. Use its first occurrence only.
        first = text not in self.seen
        if first:
            self.before[text] = tuple(self.history)
        self.history = self.history[-1:] + [text]
        if prev and prev != text:
            if first:
                self._hint(text, prev)
            if self.fresh:
                self._hint(prev, text)
        self.seen.add(text)
        self.previous, self.fresh = text, first
        return text

    def _hint(self, text, neighbor):
        if len(text) > 48 or len(neighbor) > 96 or len(_words(text)) > 4:
            return
        hints = self.by_text.setdefault(text, [])
        if len(hints) < 2 and neighbor not in hints:
            hints.append(neighbor)

    def for_texts(self, texts):
        return [" · ".join(self.by_text.get(t, ())) for t in texts]


# Ignore punctuation and spacing differences. A whole repeated sentence may
# also appear without a space between the two copies.
_RUN = re.compile(r"(.)\1{6,}|(.{2,3}?)\2{4,}|(.{4,32}?)\3{2,}", re.DOTALL)


def looping(value):
    clean = unicodedata.normalize("NFKC", value).casefold()
    compact = "".join(c for c in clean if c.isalnum() or unicodedata.category(c).startswith("M"))
    half = len(compact)//2
    if half >= 12 and compact[:half] == compact[half:]:
        return True
    if _RUN.search(compact):
        return True
    words = _words(clean)
    if len(words) >= 4 and any(len(set(words[i:i+4])) == 1 for i in range(len(words)-3)):
        return True
    for width, times in ((2, 4), (4, 3), (8, 2)):
        if len(words) >= width*times:
            counts = Counter(tuple(words[i:i+width]) for i in range(len(words)-width+1))
            if any(n >= times for n in counts.values()):
                return True
    return False


def checked_batch(translate, lines, sources, dst, limit, hints):
    """Retry only failed rows. A failed transfer leaves its source language intact."""
    values = list(lines)
    pending = list(range(len(lines)))
    counts = dict(retries=0, capped=0, loops=0, empty=0, attempts=0)
    for attempt in range(4):
        groups = {}
        for i in pending:
            groups.setdefault(sources[i], []).append(i)
        pending = []
        for lang, ids in groups.items():
            context = [hints[i] for i in ids] if not attempt and hints else None
            translated, _, cut = translate([lines[i] for i in ids], lang, dst, limit,
                                            attempt=attempt, context=context)
            if attempt:
                counts["attempts"] += len(ids)
            counts["capped"] += len(cut)
            for pos, (i, new) in enumerate(zip(ids, translated, strict=True)):
                value = new.strip()
                if not value:
                    counts["empty"] += 1
                    counts["retries"] += int(attempt < 3)
                elif looping(value):
                    counts["loops"] += 1
                elif pos not in cut:
                    values[i] = value
                    continue
                pending.append(i)
        if not pending:
            break
    return dict(values=values, kept=pending, **counts)
