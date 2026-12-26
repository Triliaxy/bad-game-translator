"""Discover readable text resources and keep their paths relative to RomFS."""
from pathlib import Path
import re

from archives import MAX_FILES, MAX_TOTAL, TEXT, eligible, files, linked, safe_name
from sarc import PACKED, Scan
from formats import Document, RESERVED

ROMFS_FOLDER = "RomFS"
RESOURCES = TEXT + PACKED


def roots(path):
    """Return (mod path origin, scan scope). Do not scan siblings of a selected subtree."""
    if not path.is_dir() or linked(path):
        raise ValueError("Dossier RomFS attendu. Choisis une arborescence déjà extraite.")
    for parent in (path, *path.parents):
        if parent.name.casefold() == "romfs":
            scope = path
            while scope != parent:
                if linked(scope):
                    raise ValueError("Source absente ou lien refusé")
                scope = scope.parent
            if linked(parent):
                raise ValueError("Source absente ou lien refusé")
            return parent, path
    child = path/"romfs"
    if linked(child):
        raise ValueError("Source absente ou lien refusé")
    root = child if child.is_dir() else path
    return root, root


def candidates(path):
    root, scope = roots(path)
    seen = set()
    result = []
    scan = Scan()
    for p in files(scope, RESOURCES):
        rel = p.relative_to(root)
        name = rel.as_posix()
        if p.suffix.lower() in PACKED and not scan.contains_messages(p):
            continue
        if any(part.casefold() == "romfs" for part in rel.parts[:-1]):
            raise ValueError("Dossier RomFS imbriqué. Choisis directement le dossier romfs d’un seul jeu.")
        safe_name(name)
        if name.casefold() in seen:
            raise ValueError("Chemin en double dans la RomFS")
        seen.add(name.casefold())
        if len(seen) > MAX_FILES:
            raise ValueError("Trop de fichiers RomFS. Sélectionne un sous-dossier de langue.")
        result.append(name)
    if not result:
        raise ValueError("Aucun texte RomFS reconnu. Choisis des fichiers TXT, JSON, CSV, TSV ou MSBT, "
                         "ou des archives SZS/SARC compatibles contenant des MSBT.")
    return tuple(sorted(result, key=str.casefold))


def load_selection(path, selection, json_key, column):
    root, scope = roots(path)
    chosen = set(selection)
    if not chosen or len(chosen) > MAX_FILES or len(chosen) != len(selection):
        raise ValueError("Sélection RomFS vide, excessive ou en double.")
    docs, total, seen = [], 0, set()
    for name in sorted(chosen, key=str.casefold):
        rel = safe_name(name)
        p = root/rel
        if (not eligible(rel, RESOURCES) or name.casefold() in seen or not p.is_relative_to(scope)
                or any(linked(root/parent) for parent in reversed(rel.parents))
                or linked(p) or not p.is_file() or not p.resolve().is_relative_to(scope.resolve())):
            raise ValueError("Sélection RomFS invalide. Choisis de nouveau le dossier.")
        seen.add(name.casefold())
        fmt = rel.suffix[1:].upper()
        field = json_key if fmt == "JSON" else column
        if fmt in ("JSON", "CSV", "TSV") and (not field or field.lower() in RESERVED):
            raise ValueError("Indique un champ de texte distinct des identifiants")
        doc, size = Document.load(p, rel, fmt, field, MAX_TOTAL-total)
        total += size
        docs.append(doc)
    return docs


# Suggestions only. The user can change both the selection and the source language.
_ALIASES = {
    "french": "fr", "français": "fr", "fra": "fr", "fre": "fr", "english": "en", "eng": "en",
    "spanish": "es", "español": "es", "spa": "es", "german": "de", "deutsch": "de",
    "ger": "de", "deu": "de", "italian": "it", "italiano": "it", "ita": "it",
    "dutch": "nl", "portuguese": "pt", "por": "pt", "russian": "ru", "rus": "ru",
    "japanese": "ja", "jpn": "ja", "jp": "ja", "korean": "ko", "kor": "ko",
    "chinese": "zh", "zho": "zh", "chs": "zh", "cht": "zh", "polish": "pl",
}


def language_hint(name, languages):
    p = Path(name)
    for part in (p.stem, *reversed(p.parts[:-1])):
        # Common layouts include fr-FR, English and menu.en_US.json.
        for token in part.casefold().split("."):
            token = re.sub(r"^(?:eu|us|jp|kr|cn|tw)(?:[_-]|(?=[a-z]{2}$))", "", token)
            for part_code in re.split("[-_]", token):
                code = _ALIASES.get(part_code, part_code)
                if code in languages:
                    return code
    return None
