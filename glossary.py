"""Local, project-specific names. Only numbered stand-ins enter the translation chain."""
from collections import Counter, defaultdict, deque
from hashlib import sha256
from itertools import chain, count
import re
import unicodedata

from archives import linked
from jobs import read, write

WORD = r"[^\W\d_]+(?:[-'’][^\W\d_]+)*"
TERM = re.compile(rf"{WORD}(?: {WORD}){{0,5}}")
COMMON = frozenset(("Je Tu Il Elle On Nous Vous Ils Elles Le La Les Un Une Des De Du Et Mais Ce Cette Ces "
              "Avec Dans Pour Ne Pas Que Quoi Non Oui Bon Ah Oh Si Alors Merci Tout Mon Ma Mes Au "
              "Par Ça En Sur Alors Voilà Là Comme Pour Tout Très C'est J'ai J'étais C’était C'était J’ai C’est "
              "Encore Moi Hé Toi Quand Quel Comment Chez Ici Bonjour Salut Allez Bonsoir Regarde Attends "
              "Quel Quelle Quels Quelles Qui Où Ou Donc Car Sans Aussi Cet Cela Sa Son Ses Ton Tes "
              "Votre Notre Vos Nos Lui Leur Après Avant Même Maintenant Toute Tous Autre Chaque "
              "Bien Bons Bonne Enfin Vite Ainsi Faut Peut-être Est-ce Parce Pourquoi Soit Assez "
              "Tiens Dis Fais Essaie Utilise Appuie Sélectionne Incline Attention Retourne Reviens "
              "Bienvenue Désolé Pardon D'accord Visiblement Heureusement Décidément Laisse-moi Vas-y "
              "Ouais Ouah Wouah Oups Zut Euh Hmm Aïe Eh Ha Houlà Pfiou Ouaf Ben OK Debout Allons-y "
              "Menu Options Accessoires Inventaire Sauvegarder Annuler Confirmer Fermer Quitter Retour "
              "The A An I You We She He They My Your No Yes This That What Why How Where Hey Hello "
              "It Is Are On Do To Of At With From For And Or Not But Go Well Thank Thanks Please").casefold().split())
TITLES = frozenset(("Maître Maitre Madame Monsieur Mademoiselle Mamzelle Seigneur Dame Roi Reine "
                    "Prince Princesse Docteur Professeur Capitaine Général Sir Miss Mr Mrs King Queen "
                    "Lord Lady Master Captain Princess Doctor Professor").casefold().split())
TITLE = re.compile(r"(?<!\w)(?:" + "|".join(sorted(TITLES)) + r") +", re.I)
ELISION = re.compile(r"(?i)^(?:[dlqjstcnm]|qu)['’](?=[^\W\d_])")
LIMIT = 256


def ordinary(word):
    word = key(word)
    return bool(word in COMMON or word in TITLES or ELISION.match(word)
                or re.fullmatch(r"(?:a+h+|o[ouh]+|h+m+|n+o+n+|ha(ha)+|[aeiou]+)", word))


def discover(texts, *, rejected=None):
    """Count distinct lines and check capitalization against lowercase uses."""
    counts, lower, starts = Counter(), Counter(), Counter()
    samples, spelling = {}, {}
    for text in texts:
        seen = set()
        shouting = text.isupper()
        previous = None
        for match in re.finditer(WORD, text):
            word = ELISION.sub("", match[0])
            start = match.end() - len(word)
            term = key(word)
            initial = (len(word) == 1 and previous and word.isupper() and term not in COMMON
                       and not shouting and text[previous[1]:start] == " ")
            if not initial and (not 2 <= len(word) <= 48 or ordinary(word)):
                previous = None
                continue
            if not word[0].isupper():
                if term in lower or len(lower) < 100000:
                    lower[term] += 1
                previous = None
                continue
            prefix = text[max(0, start-8):start].rstrip(' \t\n«"“„')
            internal = prefix[-1:] not in ("", ".", "!", "?", "…")
            # Keep names such as "Alice" in "Alice arrives" and "Alice leaves".
            # Repeated standalone shouts and headings are poor evidence.
            following = text[match.end():match.end()+8].lstrip()
            if not internal and term not in seen and following[:1].islower():
                starts[term] += 1
            terms = [] if initial else [word]
            if previous and text[previous[1]:start] == " ":
                terms.append(previous[0]+" "+word)
            previous = None if initial else (word, match.end())
            for candidate in terms:
                term = key(candidate)
                if term not in samples and len(samples) >= 30000:
                    continue
                if term not in spelling or spelling[term].isupper():
                    spelling[term] = candidate
                if term in seen or len(term) > 60:
                    continue
                seen.add(term)
                counts[term] += 1
                item = samples.setdefault(term, [False, []])
                item[0] |= (internal or " " in term) and not shouting
                if len(item[1]) < 2:
                    item[1].append(text[max(0, match.start()-60):match.start()+85])
    found = {term: samples[term][1] for term, n in counts.most_common()
             if n >= 2 and (samples[term][0] or starts[term] >= 2 and starts[term]*4 >= n*3)
             and (" " in term or lower[term]*5 <= n)}
    for term in list(found):
        if " " in term:
            # A character also seen alone must not get a second alias in a phrase.
            first, last = term.split()
            if ((len(last) == 1 and (first not in found or counts[first] == counts[term]))
                    or counts[first] == counts[last] == counts[term]):
                for part in (first, last):
                    found.pop(part, None)
            else:
                found.pop(term)
    if rejected is not None:
        # A previous version may already have saved these false positives.
        # Do not suppress explicitly added rare names or entries beyond LIMIT.
        rejected.update(term for term, n in counts.items() if n >= 2 and term not in found)
    return {spelling[k]: found[k] for k in list(found)[:LIMIT]}


def automatic(data, samples, rejected=()):
    """Ignore old spurious entries without changing the saved dictionary."""
    known = {key(n) for n in (*samples, *data)}
    active = {}
    for name, alias in data.items():
        head, _, tail = key(name).partition(" ")
        if head in TITLES and tail in known:
            continue
        if key(name) in rejected or ordinary(name) or any(part in COMMON for part in key(name).split()):
            continue
        active[name] = alias
    return active


def location(base, s):
    project = sha256(str(s.path.resolve()).casefold().encode()).hexdigest()
    return base/"glossaries"/f"{project}-{s.src}-{s.dst}.json"


def valid(name):
    return (isinstance(name, str) and len(name) <= 64 and TERM.fullmatch(name)
            and all(c.isalpha() or c in " -'’" for c in name))


def key(name):
    return unicodedata.normalize("NFKC", name).casefold().replace("’", "'")


def validate(data):
    if not isinstance(data, dict) or len(data) > 2048:
        raise ValueError("Dictionnaire de noms invalide")
    sources, targets = set(), set()
    for name, alias in data.items():
        if not valid(name) or not valid(alias) or key(name) in sources or key(alias) in targets:
            raise ValueError("Dictionnaire de noms invalide ou doublon")
        sources.add(key(name))
        targets.add(key(alias))
    if any(key(alias) != key(name) and key(alias) in sources for name, alias in data.items()):
        raise ValueError("Dictionnaire de noms ambigu")
    return data


def load(path):
    if linked(path.parent) or linked(path) or path.exists() and path.stat().st_size > 2 << 20:
        raise ValueError("Dictionnaire de noms invalide")
    return validate(read(path)) if path.exists() else {}


def save(path, data):
    validate(data)
    if linked(path.parent) or linked(path) or linked(path.with_suffix(".tmp")):
        raise ValueError("Dictionnaire de noms invalide")
    path.parent.mkdir(parents=True, exist_ok=True)
    write(path, data)


def pattern(names):
    terms = sorted(names, key=len, reverse=True)
    alternatives = [re.escape(n).replace("’", "'").replace("'", "['’]") for n in terms]
    return re.compile(r"(?<!\w)(?:" + "|".join(alternatives) + r")(?!\w)", re.I) if terms else None


class Mask:
    """Reject missing, doubled or invented references before ranking a candidate."""
    def __init__(self, names, texts):
        # A title and its name travel together, but share the bare name's alias.
        # Explicit longer entries in a manual dictionary take precedence.
        forms = {key(n): ("", n) for n in names}
        bare = pattern(names)
        numbers = set()
        if bare:
            for text in texts:
                numbers.update(re.findall(r"\d+", text))
                for title in TITLE.finditer(text):
                    match = bare.match(text, title.end())
                    if match and key(match[0]) in forms and not bare.match(text, title.start()):
                        name = forms[key(match[0])][1]
                        forms.setdefault(key(title[0]+name), (title[0], name))
        # Common four-digit numbers are single M2M100 tokens in many contexts.
        # Reserve a separate code for each form and skip all source numbers.
        available = (str(n) for n in chain(range(2019, 1899, -1), count(2020)) if str(n) not in numbers)
        self.codes = {form: next(available) for form in forms}
        self.decode = {code: forms[form] for form, code in self.codes.items()}
        # Case folding can change length (e.g. sharp s). Match real spellings.
        self.regex = pattern(title + name for title, name in forms.values())

    def protect(self, text):
        if not self.regex:
            return text
        return self.regex.sub(lambda m: self.codes.get(key(m[0]), m[0]), text)

    def intact(self, masked, draft):
        def codes(text):
            return Counter(x for x in re.findall(r"\d+", text) if x in self.decode)
        return codes(masked) == codes(draft)

    def restore(self, masked, draft, aliases, *, source=None):
        if not self.regex:
            return draft
        if not self.intact(masked, draft):
            return None
        # Two mentions of the same person can carry differently capitalized titles.
        prefixes = defaultdict(deque)
        if source is not None:
            for match in self.regex.finditer(source):
                code = self.codes.get(key(match[0]))
                if code and (title := self.decode[code][0]):
                    prefixes[code].append(match[0][:len(title)])

        def replace(m):
            if m[0] not in self.decode:
                return m[0]
            title, name = self.decode[m[0]]
            if title and prefixes[m[0]]:
                title = prefixes[m[0]].popleft()
            # Some routes drop the spaces around numbers. Avoid fusing the
            # restored name to a Latin word on either side of the marker.
            left = draft[m.start()-1:m.start()] if m.start() else ""
            right = draft[m.end():m.end()+1]
            before = " " if left and "LATIN" in unicodedata.name(left, "") else ""
            after = " " if right and "LATIN" in unicodedata.name(right, "") else ""
            return before + title + aliases[name] + after
        return re.sub(r"\d+", replace, draft)

    def original(self, source, aliases):
        masked = self.protect(source)
        return self.restore(masked, masked, aliases, source=source)
