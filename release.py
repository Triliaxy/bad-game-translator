"""Vérification locale du périmètre public. Aucun téléversement."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import stat
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parent
PUBLIC = frozenset(""".gitignore
README.md
README.fr.md
AGENTS.md
.agents/docs/code-map.md
.agents/docs/files-and-release.md
.agents/docs/github.md
.github/PULL_REQUEST_TEMPLATE.md
.github/ISSUE_TEMPLATE/bug_report.yml
.github/ISSUE_TEMPLATE/config.yml
.github/ISSUE_TEMPLATE/feature_request.yml
docs/user-guide.md
docs/user-guide.fr.md
ARCHITECTURE.md
CONTRIBUTING.md
LICENSE.md
LEGAL.md
requirements.in
requirements.txt
assets/icon.svg
Launcher.cs
Install.cmd
app.py
archives.py
bgt.py
build.ps1
comedy.py
hardware.py
panels.py
glossary.py
test_comedy.py
demo.py
engine.py
formats.py
jobs.py
msbt.py
presets.py
quality.py
release.py
rewrite.py
romfs.py
sarc.py
setup.ps1
setup-rewrite.ps1
test_bgt.py
test_jobs.py
test_msbt.py
test_quality.py
test_release.py
test_rewrite.py
test_sarc.py
test_ui.py
ui_style.py
ui_text.py""".splitlines())
# Only these previously published blobs may appear under a retired path in Git history.
HISTORICAL_BLOBS = {
    "NOTICES.md": frozenset({
        "55cc24c6e79de74a39441b8e78ea18fb48a9595f",
        "e8e242b1040f23882b5bfaa48a2f8f221bafda2f",
        "396c80d6211db834d17601616825dc88d88f1ab4",
        "bdaf642f3a55e719fd2d3e9c4a58d74d8ae1c905",
        "cf58a05622a9b986b7e30f74ab1a8d27c716da78",
        "8458480e53e77345bd5362ae3740c25157a53cd0",
    }),
}
LIMIT = 512 << 10
SENSITIVE = re.compile(
    r"(?i)(?:[A-Z]:[\\/]+(?:Users|Documents and Settings)[\\/]+|/(?:home|Users)/[^\s/]+/|"
    r"\b(?:sk-proj-|sk-live-|sk_live_|xox[baprs]-)[\w-]{16,}|\bAKIA[A-Z0-9]{16}\b|"
    r"https?://[^\s/@]+:[^\s/@]+@[^\s/]+|"
    r"-----BEGIN [\w ]*PRIVATE KEY-----|(?:gh[pousr]_|github_pat_)[a-z0-9_]{20,}|"
    r"\b(?:prod|title|master|header|key_area|device|bis|package[12])_?key\w*\s*=\s*[0-9a-f]{24,}|"
    r"""(?:token|password|api_key)\s*[:=]\s*['"][^'">\s]{12,}|"""
    r"data:[^,\n]+;base64,|[A-Za-z0-9+/]{200,}={0,2}|"
    r'"(?:parts|translation|messages_vides_a_revoir)"\s*:\s*[\[{"0-9])')


EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PRIVATE_CONTENT = re.compile(r"(?i)(?:\b0100[0-9a-f]{12}\b|\b(?:[a-z]\:[\\/])?[\w.-]+\.bffnt(?:\.zst)?\b)")


def validate(name, data):
    if name not in PUBLIC:
        raise ValueError(f"Fichier refusé — {name!r}")
    _validate_content(name, data)


def _validate_content(name, data):
    if not 0 < len(data) <= LIMIT or b"\0" in data:
        raise ValueError(f"Fichier refusé — {name!r}")
    text = data.decode("utf8")
    if EMAIL.search(text):
        raise ValueError(f"Adresse personnelle inattendue — {name}")
    if SENSITIVE.search(text) or PRIVATE_CONTENT.search(text):
        raise ValueError(f"Contenu privé potentiel — {name}")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def check_git():
    # L'index et l'historique de main peuvent contenir des données absentes du dossier de travail.
    sets = [git("ls-files", "-s", "-z")]
    sets.extend(git("ls-tree", "-r", "-z", rev.decode())
                for rev in git("rev-list", "main").splitlines())
    seen = set()
    for listing in sets:
        for record in listing.split(b"\0"):
            if not record:
                continue
            entry, raw = record.split(b"\t", 1)
            name = raw.decode("utf8")
            mode, second, third = entry.decode().split()
            historical = second == "blob" and third in HISTORICAL_BLOBS.get(name, ())
            if (name not in PUBLIC and not historical) or mode not in {"100644", "100755"}:
                raise ValueError(f"Entrée Git interdite — {name!r}")
            oid = third if second == "blob" else second
            if (name, oid) not in seen:
                if int(git("cat-file", "-s", oid)) > LIMIT:
                    raise ValueError("Objet Git excessif")
                _validate_content(name, git("cat-file", "blob", oid))
                seen.add((name, oid))
    return len(seen)


def check_index(expected):
    # Reject partial staging, missing paths or a different snapshot from the reviewed copy.
    index = {}
    for entry in git("ls-files", "-s", "-z").split(b"\0"):
        if not entry:
            continue
        meta, name = entry.split(b"\t", 1)
        mode, oid, stage = meta.decode().split()
        if stage != "0" or mode != "100644":
            raise ValueError("Index non conforme")
        index[name.decode("utf8")] = git("cat-file", "blob", oid)
    if index != expected:
        raise ValueError("Les fichiers indexés et les sources vérifiées doivent être identiques")



def sources():
    data = {}
    for name in sorted(PUBLIC):
        p = ROOT/name
        if p.is_symlink() or p.resolve() != p or not p.is_file() or p.stat().st_size > LIMIT:
            raise ValueError(f"Fichier absent, lié ou excessif — {name}")
        data[name] = p.read_bytes()
        validate(name, data[name])
    return data


def verify(package, expected):
    if package.stat().st_size > 16 << 20:
        raise ValueError("Paquet trop grand")
    with zipfile.ZipFile(package) as z:
        if len(z.infolist()) != len(PUBLIC) or set(z.namelist()) != PUBLIC or z.comment:
            raise ValueError("Liste du paquet non conforme")
        for entry in z.infolist():
            if (entry.file_size > LIMIT or entry.extra or entry.comment or entry.flag_bits & 1
                    or not stat.S_ISREG(entry.external_attr >> 16)
                    or entry.orig_filename != entry.filename):
                raise ValueError("Entrée de paquet anormale")
            value = z.read(entry)
            validate(entry.filename, value)
            if value != expected[entry.filename]:
                raise ValueError("Paquet différent du code contrôlé")
    if package.read_bytes() != packaged_bytes(expected):
        raise ValueError("Octets supplémentaires ou encodage ZIP différent")


def packaged_bytes(expected):
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name, value in sorted(expected.items()):
            validate(name, value)
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            z.writestr(info, value, compress_type=zipfile.ZIP_DEFLATED)
    return buffer.getvalue()


def bundle(package, expected):
    if set(expected) != PUBLIC:
        raise ValueError("Liste de sources incomplète")
    package.parent.mkdir(parents=True, exist_ok=True)
    data = packaged_bytes(expected)
    with package.open("xb") as f:
        f.write(data)
    verify(package, expected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", action="store_true")
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    print("Versions Git vérifiées", check_git())
    data = sources()
    check_index(data)
    print("Fichiers sources vérifiés", len(data))
    if args.bundle:
        fingerprint = sha256(b"".join(sha256(d).digest() for d in data.values())).hexdigest()[:12]
        package = ROOT/"local"/"public"/f"bad-game-translator-{fingerprint}.zip"
        if not package.exists():
            bundle(package, data)
        verify(package, data)
        print("Paquet local contrôlé", package)
    if args.verify:
        verify(args.verify, data)
        print("Archive conforme")
