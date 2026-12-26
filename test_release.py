from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

from release import HISTORICAL_BLOBS, PUBLIC, bundle, check_git, check_index, validate, verify


class ReleaseTest(unittest.TestCase):
    def test_refuse_unknown_private_and_binary(self):
        for name, value in [("local/input.txt", b"private"), ("ROM.msbt", b"test"),
                            ("README.md", b"C:"+br"\\Users\\demo\\folder"),
                            ("app.py", b"sk-proj-"+b"x"*30),
                            ("setup.ps1", b"https://demo:example"+bytes([64])+b"host.test/"),
                            ("README.md", b"\x00"), ("README.md", b"/home"+b"/player/Documents"),
                            ("app.py", b"ghp_"+b"x"*36), ("README.md", b"master_key = "+b"1"*32)]:
            with self.assertRaises(ValueError):
                validate(name, value)

    def test_git_rejects_staged_file(self):
        staging = b"100644 abc 0\tlocal/dump.json\0"
        with patch("release.git", side_effect=[staging, b""]), self.assertRaises(ValueError):
            check_git()

    def test_git_checks_main_history_only(self):
        with patch("release.git", side_effect=[b"", b""]) as git:
            self.assertEqual(check_git(), 0)
        self.assertEqual(git.call_args_list[1].args, ("rev-list", "main"))

    def test_retired_documents_are_allowed_only_as_reviewed_history(self):
        for name, blobs in HISTORICAL_BLOBS.items():
            oid = next(iter(blobs))
            entry = f"100644 blob {oid}\t{name}\0".encode()
            staged = f"100644 {oid} 0\t{name}\0".encode()
            self.assertNotIn(name, PUBLIC)
            with self.assertRaises(ValueError):
                validate(name, b"example")
            with patch("release.git", side_effect=[staged, b""]), self.assertRaises(ValueError):
                check_git()
            with patch("release.git", side_effect=[b"", b"rev", entry, b"7", b"example"]):
                self.assertEqual(check_git(), 1)
            unknown = entry.replace(oid.encode(), b"0"*40)
            with patch("release.git", side_effect=[b"", b"rev", unknown]), self.assertRaises(ValueError):
                check_git()
            with patch("release.git", side_effect=[b"", b"rev", entry, b"1", b"\0"]), self.assertRaises(ValueError):
                check_git()

    def test_linked_project_documents_are_in_source_package(self):
        root = Path(__file__).resolve().parent
        for name in sorted(PUBLIC):
            if not name.endswith(".md"):
                continue
            text = (root/name).read_text(encoding="utf8")
            for link in re.findall(r"\]\(([\w./-]+\.md)(?:#[^)]*)?\)", text):
                target = ((root/name).parent/link).resolve().relative_to(root).as_posix()
                with self.subTest(document=name, target=target):
                    self.assertIn(target, PUBLIC)

    def test_source_only_scope_has_no_game_permission_gate(self):
        root = Path(__file__).resolve().parent
        contributing = (root/"CONTRIBUTING.md").read_text(encoding="utf8")
        legal = (root/"LEGAL.md").read_text(encoding="utf8")
        for obsolete in ("permission for each game or mod used",
                         "l’autorisation pour chaque jeu ou mod utilisé"):
            self.assertNotIn(obsolete, contributing)
        for expected in ("does not maintain a game-by-game permission register",
                         "ne tient aucun registre d’autorisations jeu par jeu"):
            self.assertIn(expected, contributing)
        for expected in ("The source release contains no game, mod",
                         "La publication des sources ne contient aucun jeu, mod"):
            self.assertIn(expected, legal)

    def test_limitations_link_to_mit_in_both_languages(self):
        root = Path(__file__).resolve().parent
        legal = (root/"LEGAL.md").read_text(encoding="utf8")
        for heading, label in (("Limitations", "MIT License"), ("Limites", "licence MIT")):
            section = legal.partition(f"### {heading}\n")[2].partition("\n##")[0]
            self.assertIn(f"[{label}](LICENSE.md)", section)

    def test_cpu_cuda_engine_wheels_are_verified_before_install(self):
        root = Path(__file__).resolve().parent
        text = (root/"setup.ps1").read_text(encoding="utf8")
        start = text.index("} elseif ($Engine -in @('CPU', 'CUDA')) {")
        end = text.index("    uv pip install --python .venv/Scripts/python.exe --require-hashes", start)
        block = text[start:end]
        for digest in ("a4e06b4f441675d26b462123c8a83e77c55f1ec8ebc081203be2db1ea8054add",
                       "3a01f0b64c10a82d444d9fd06b3e8c567b1158b76b2764b8f51bfd8f535064b0"):
            self.assertIn(digest, block)
        self.assertIn("https://download-r2.pytorch.org/whl/$flavor/", block)
        self.assertIn('bgt.check_download(*sys.argv[1:])" $wheel $wheelHash', block)
        self.assertIn('bgt.check_download(*sys.argv[1:])" $partial $wheelHash', block)
        self.assertLess(block.index("$partial $wheelHash"), block.rindex("uv pip install"))
        self.assertNotIn('"torch==2.9.1+$flavor"', block)

    def test_rocm_artifacts_are_verified_before_install(self):
        root = Path(__file__).resolve().parent
        text = (root/"setup.ps1").read_text(encoding="utf8")
        start = text.index("    if ($Engine -eq 'ROCm') {")
        end = text.index("    } elseif ($Engine -in @('CPU', 'CUDA')) {", start)
        block = text[start:end]
        for digest in ("f68989d48df71cbfc3cb68bf705dc37c0f56e9666feddb59a1a0f5ff7539fe1c",
                       "19e6ee67e13432b7c1e8a4077df795dcb1239546ae314700c4b4d97e5b4b8f63",
                       "c7fe0b0731af8896093ff69e11496830d3cb6a4aed73e895c60b7cbdc200be92",
                       "9084902eaa69213a00a90784ad89e6e5fe73c702df0cc6cc3a70d777c7a6142b",
                       "e88bf270163b48f7f27f7ea3db5ffb3be4ba107301933022bcb3c6ddedfeeabb"):
            self.assertIn(digest, block)
        self.assertEqual(block.count("bgt.check_download"), 2)
        self.assertIn('bgt.check_download(*sys.argv[1:])" $file $artifact.Hash', block)
        self.assertIn('bgt.check_download(*sys.argv[1:])" $partial $artifact.Hash', block)
        self.assertIn("$packages = @($artifacts | ForEach-Object { Join-Path $wheelDir $_.Name })", block)
        self.assertIn("uv pip install --python .venv/Scripts/python.exe $packages", block)
        self.assertLess(block.index("$partial $artifact.Hash"), block.rindex("uv pip install"))
        for name in ("README.md", "README.fr.md", "docs/user-guide.md", "docs/user-guide.fr.md", "ARCHITECTURE.md"):
            document = (root/name).read_text(encoding="utf8")
            self.assertNotIn("without pinned hashes", document)
            self.assertNotIn("sans empreintes épinglées", document)
            self.assertNotIn("not covered by those pinned wheel hashes", document)

    def test_reject_email_in_all_public_files(self):
        address = b"demo" + bytes([64]) + b"example.org"
        for name in PUBLIC:
            with self.subTest(name=name), self.assertRaises(ValueError):
                validate(name, b"Contact <" + address + b">")

    def test_reject_partial_or_different_staging(self):
        entry = b"100644 abc 0\tREADME.md\0"
        for expected in ({"README.md": b"other"}, {"README.md": b"doc", "app.py": b"new"}):
            with patch("release.git", side_effect=[entry, b"doc"]), self.assertRaises(ValueError):
                check_index(expected)
        with patch("release.git", side_effect=[entry, b"doc"]):
            check_index({"README.md": b"doc"})

    def test_package(self):
        with TemporaryDirectory() as tmp:
            package = Path(tmp)/"source.zip"
            data = {n: b"ok" for n in PUBLIC}
            bundle(package, data)
            self.assertRaises(ValueError, verify, package, data | {"app.py": b"changed"})
            original = package.read_bytes()
            package.write_bytes(original+b"extra")
            self.assertRaises(ValueError, verify, package, data)
            package.write_bytes(original)
            with zipfile.ZipFile(package, "a") as z:
                z.writestr("local/dump.txt", "forbidden")
            self.assertRaises(ValueError, verify, package, data)
