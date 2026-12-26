"""Adaptateurs de textes génériques. Les balises ne sont jamais envoyées au modèle."""
import codecs
import csv
from dataclasses import dataclass
import io
import json
from pathlib import Path
import re

from archives import MAX_FILE, MAX_FILES, MAX_TOTAL, files
from sarc import Archive, PACKED, Scan
from msbt import messages, replace_txt, verify_msbt, write_checked

GENERIC = "Fichiers de traduction"
FORMATS = {"TXT": (".txt",), "JSON": (".json",), "CSV": (".csv",),
           "TSV": (".tsv",), "MSBT": (".msbt",) + PACKED}
# Délimiter les fragments traduisibles. Les sauts, icônes et jetons restent littéraux.
TOKEN = re.compile(
    r"(<[^<>\r\n]+>|\{[^{}\r\n]*\}|\[[^\[\]\r\n]*\]|"
    r"\$[A-Za-z_]\w*|%(?:\d+\$|\(\w+\))?[-+#0 ]*\d*(?:\.\d+)?[diuoxXfFeEgGcspr%]|"
    r"\\[a-zA-Z]+(?:\[\d+\])?|[\x00-\x1f\ue000-\uf8ff]|\$\{[^}]*\})")
RESERVED = {"id", "key", "uuid", "name_id", "label", "index", "code", "path", "file", "guid"}


def check_generated(mapping, fmt):
    """Un jeton inventé par le modèle ne doit pas invalider tout le projet."""
    rejected = []
    for original, value in mapping.items():
        if (not value.strip() or TOKEN.search(value)
                or fmt in ("CSV", "TSV") and value.lstrip().startswith(("=", "+", "-", "@"))):
            rejected.append(original)
            mapping[original] = original
    return rejected


def segment(value, convert):
    # Les syntaxes imbriquées (ex. ICU pluriel) sont opaques.
    if value.count("{") != value.count("}") or re.search(r"\{[^}]*\{", value):
        return value
    parts = TOKEN.split(value)
    for i in range(0, len(parts), 2):
        chunk = parts[i]
        text = chunk.strip()
        if not any(c.isalpha() for c in text):
            continue
        result = convert(text)
        if not isinstance(result, str) or not result.strip() or TOKEN.search(result):
            raise ValueError("Texte vide ou nouveau jeton réservé dans la traduction")
        start = len(chunk)-len(chunk.lstrip())
        parts[i] = chunk[:start] + result + chunk[start+len(text):]
    out = "".join(parts)
    if TOKEN.findall(out) != TOKEN.findall(value):
        raise ValueError("Jeton modifié")
    return out


def unique_object(items):
    values = dict(items)
    if len(values) != len(items):
        raise ValueError("Clé JSON dupliquée")
    return values


def map_json(data, field, convert):
    if field == "*":
        if not isinstance(data, dict) or not all(isinstance(v, str) for v in data.values()):
            raise ValueError("Le mode * exige un dictionnaire plat clé → texte")
        return {k: segment(v, convert) if k.lower() not in RESERVED else v for k, v in data.items()}

    def visit(value):
        if isinstance(value, dict):
            return {k: segment(v, convert) if k == field and isinstance(v, str) else visit(v)
                    for k, v in value.items()}
        if isinstance(value, list):
            return [visit(v) for v in value]
        return value
    return visit(data)


def tabular(text, fmt, field, convert):
    dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;") if fmt == "CSV" else "excel-tab"
    rows = list(csv.reader(io.StringIO(text, newline=""), dialect, strict=True))
    if not rows or rows[0].count(field) != 1:
        raise ValueError(f"Colonne absente ou ambiguë — {field}")
    col = rows[0].index(field)
    for row in rows[1:]:
        if not row:
            continue
        if len(row) != len(rows[0]):
            raise ValueError("Colonnes incohérentes")
        if row[col].lstrip().startswith(("=", "+", "-", "@")):
            continue
        new = segment(row[col], convert)
        if new.lstrip().startswith(("=", "+", "-", "@")):
            raise ValueError("Début de cellule à risque après traduction")
        row[col] = new
    target = io.StringIO(newline="")
    csv.writer(target, dialect, lineterminator="\r\n" if "\r\n" in text else "\n").writerows(rows)
    output = target.getvalue()
    if list(csv.reader(io.StringIO(output, newline=""), dialect, strict=True)) != rows:
        raise ValueError("Contrôle CSV impossible")
    return output


@dataclass
class Document:
    name: Path
    raw: bytes | Archive
    fmt: str
    field: str

    @classmethod
    def load(cls, path, name, fmt, field, remaining):
        size = path.stat().st_size
        if size > min(remaining, MAX_FILE):
            raise ValueError("Limite de fichiers dépassée")
        with path.open("rb") as stream:
            raw = stream.read(size + 1)
        if len(raw) != size:
            raise ValueError("Sélection RomFS modifiée. Choisis de nouveau le dossier.")
        if name.suffix.lower() in PACKED:
            archive = Archive.read(raw, remaining)
            return cls(name, archive, "MSBT", field), max(size, len(archive.raw))
        return cls(name, raw, fmt, field), size

    @property
    def packed_messages(self):
        if isinstance(self.raw, Archive):
            return sum(e.message for e in self.raw.entries) if self.raw.entries else 1
        return 0

    def transform(self, convert, destination=None, *, reset=None):
        target = destination/self.name if destination else None

        def revise(path, data):
            if reset:
                reset()
            return [[segment(p, convert) if isinstance(p, str) else p for p in r["parts"]]
                    for r in messages(path, data)]

        if isinstance(self.raw, Archive):
            changes = {}
            total = 0
            for entry, data in self.raw.messages():
                path = entry.path if entry else self.name
                revised = revise(path, data)
                if target:
                    new = replace_txt(data, revised)
                    total += len(new)
                    if total > MAX_FILE:
                        raise ValueError("Limite de taille des messages dans l’archive")
                    verify_msbt(data, path, new, revised)
                    if new != data:
                        changes[entry] = new
            if target:
                self.raw.write(target, changes)
            return
        if self.fmt == "MSBT":
            revised = revise(self.name, self.raw)
            if target:
                write_checked(self.raw, target, revised)
            return
        if reset:
            reset()
        text = self.raw.decode("utf-8-sig")
        if "\0" in text:
            raise ValueError("Fichier binaire ou UTF-16 inattendu")
        if self.fmt == "TXT":
            value = segment(text, convert)
        elif self.fmt == "JSON":
            data = json.loads(text, object_pairs_hook=unique_object)
            transformed = map_json(data, self.field, convert)
            value = json.dumps(transformed, ensure_ascii=False, indent=2, allow_nan=False)
            if transformed != json.loads(value):
                raise ValueError("Contrôle JSON impossible")
        elif self.fmt in ("CSV", "TSV"):
            value = tabular(text, self.fmt, self.field, convert)
        else:
            raise ValueError("Format inconnu")
        if target:
            target.parent.mkdir(parents=True, exist_ok=True)
            data = value.encode("utf-8-sig" if self.raw.startswith(codecs.BOM_UTF8) else "utf8")
            with target.open("xb") as f:
                f.write(data)
            if target.read_bytes() != data:
                raise ValueError("Échec du contrôle de l'export")


def load_documents(root, fmt, field):
    if fmt in ("CSV", "TSV", "JSON") and (not field or field.lower() in RESERVED):
        raise ValueError("Indique un champ de texte distinct des identifiants")
    total = 0
    docs = []
    scan = Scan()
    for path in files(root, FORMATS[fmt]):
        if path.suffix.lower() in PACKED and root.is_dir() and not scan.contains_messages(path):
            continue
        if len(docs) >= MAX_FILES:
            raise ValueError("Limite de fichiers dépassée")
        name = path.relative_to(root if root.is_dir() else root.parent)
        doc, size = Document.load(path, name, fmt, field, MAX_TOTAL-total)
        total += size
        docs.append(doc)
    if not docs:
        raise ValueError(f"Aucun fichier {fmt} compatible")
    return docs
