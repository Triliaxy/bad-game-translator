"""Import local en lecture seule et décompression sélective en dossier privé."""
from contextlib import contextmanager
import os
from pathlib import Path
import re
import stat
from tempfile import TemporaryDirectory
import zipfile

MAX_FILES = 4096
MAX_FILE = 16 << 20
MAX_TOTAL = 128 << 20
TEXT = (".txt", ".json", ".csv", ".tsv", ".msbt")
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[0-9¹²³])(?:\s*\.|$)", re.I)
PRIVATE = re.compile(r"(?:^|[_. -])(keys?|prod\.keys|title\.keys|passwords?|secrets?|tokens?|credentials?|private|\.env)(?:[_. -]|$)", re.I)


def safe_name(name):
    parts = name.split("/")
    if (len(name) > 512 or len(parts) > 32 or re.search(r'[\\:<>"|?*\x00-\x1f]', name)
            or any(not p or p.endswith((" ", ".")) or DEVICE.match(p) for p in parts)):
        raise ValueError(f"Chemin interdit dans la source — {name[:90]!r}")
    return Path(*parts)


def linked(path):
    return path.is_symlink() or bool(getattr(path, "is_junction", lambda: False)())


def eligible(path, suffixes=TEXT):
    return (path.name.lower().endswith(suffixes)
            and not any(p.startswith(".") or PRIVATE.search(p) for p in path.parts))


def files(root, suffixes):
    if root.is_file():
        if not eligible(Path(root.name), suffixes) or linked(root):
            raise ValueError("Format non pris en charge ou nom réservé")
        yield root
        return
    visited = 0
    for base, dirs, names in os.walk(root, onerror=lambda e: (_ for _ in ()).throw(e)):
        visited += len(dirs)+len(names)
        if visited > 100000:
            raise ValueError("Dossier trop grand. Sélectionne le sous-dossier de textes.")
        dirs[:] = sorted(n for n in dirs if not n.startswith(".") and not PRIVATE.search(n)
                         and not linked(Path(base)/n))
        for name in sorted(names):
            p = Path(base)/name
            if eligible(p.relative_to(root), suffixes):
                if linked(p) or not p.is_file():
                    raise ValueError("Fichier spécial ou lien refusé")
                safe_name(p.relative_to(root).as_posix())
                yield p


class Sink:
    def __init__(self, base, allowed):
        self.base, self.allowed = base, allowed
        self.names = set()
        self.total = 0

    def add(self, name, size, read):
        rel = safe_name(name)
        key = rel.as_posix().casefold()
        if key in self.names or len(self.names) >= MAX_FILES:
            raise ValueError("Chemin en double ou trop de fichiers")
        self.names.add(key)
        if not eligible(rel, self.allowed):
            return
        self.total += size
        if not 0 <= size <= MAX_FILE or self.total > MAX_TOTAL:
            raise ValueError("Limite de décompression atteinte")
        out = self.base/rel
        if not out.resolve().is_relative_to(self.base.resolve()):
            raise ValueError("Sortie hors du dossier temporaire")
        data = read()
        if len(data) != size:
            raise ValueError("Taille extraite incorrecte")
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("xb") as f:
            f.write(data)


def unzip(path, sink):
    if path.stat().st_size > MAX_TOTAL:
        raise ValueError("ZIP trop grand")
    with zipfile.ZipFile(path) as archive:
        if len(archive.infolist()) > MAX_FILES:
            raise ValueError("Trop d'entrées ZIP")
        for entry in archive.infolist():
            kind = stat.S_IFMT(entry.external_attr >> 16)
            if (entry.flag_bits & 1 or kind not in (0, stat.S_IFREG, stat.S_IFDIR)
                    or entry.external_attr & 0x400 or entry.orig_filename != entry.filename
                    or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                raise ValueError("Entrée ZIP protégée, spéciale ou incompatible")
            if entry.is_dir():
                safe_name(entry.filename[:-1])
                continue
            if entry.file_size > MAX_FILE or entry.file_size > max(1, entry.compress_size)*200:
                raise ValueError("Taille ou taux de compression excessif")
            def read():
                with archive.open(entry) as stream:
                    return stream.read(entry.file_size+1)
            sink.add(entry.filename, entry.file_size, read)


def decompress(data, limit=32 << 20):
    import zstandard as zstd
    size = zstd.frame_content_size(data)
    if size > limit:
        raise ValueError("Taille Zstandard excessive")
    result = zstd.ZstdDecompressor(max_window_size=limit // 1024).decompress(
        data, max_output_size=limit, allow_extra_data=False)
    if len(result) > limit:
        raise ValueError("Flux Zstandard trop grand")
    return result


def zstd_file(path, sink):
    rel = safe_name(path.stem)
    if not eligible(rel, sink.allowed) or path.stat().st_size > MAX_FILE:
        raise ValueError("Fichier .zst incompatible")
    data = decompress(path.read_bytes(), MAX_FILE)
    sink.add(path.stem, len(data), lambda: data)


READERS = {".zip": unzip, ".zst": zstd_file}


@contextmanager
def source(path, suffixes):
    path = Path(path)
    if linked(path) or not path.exists():
        raise ValueError("Source absente ou lien refusé")
    if path.is_dir() or path.suffix.lower() not in READERS:
        yield path
        return
    if PRIVATE.search(path.name):
        raise ValueError("Nom réservé")
    with TemporaryDirectory(prefix="bgt-") as tmp:
        folder = Path(tmp)
        READERS[path.suffix.lower()](path, Sink(folder, suffixes))
        yield folder
