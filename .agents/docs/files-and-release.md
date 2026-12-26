# Files and release

## Add a file

Git ignores everything that is not explicitly allowed. For each new public file:

1. Add it to `.gitignore` with `!/path`. For a file in a new folder, copy the `docs/` pattern: allow the folder, ignore its contents, then allow the file.
2. Add the same path to `PUBLIC` in `release.py`.
3. Add it to the `git add` command in both halves of `CONTRIBUTING.md` if it is a document or configuration file.

## Rename or remove a file

`release.py` checks every version reachable from `main`, so the old path remains in history. After removing it from `.gitignore` and `PUBLIC`, add the hashes of its published versions to `HISTORICAL_BLOBS`, as done for `NOTICES.md`. Never add a hash to hide private content.

## Content the check rejects

`validate` in `release.py` refuses email addresses, personal Windows, macOS or Linux paths, credentials, long Base64 strings, files over 512 KiB and some game-related identifiers. This includes documentation and test data. Build such test values in pieces, as `test_release.py` does.

Fix the content rather than relaxing the check. Content committed to `main` stays in its history, so a later correction does not make the check pass. If private data has been committed, stop and tell the user.

## Edit setup scripts and documents

- `setup.ps1` must keep its UTF-8 BOM. Windows PowerShell 5.1 misreads its accents without it.
- `Install.cmd` contains only ASCII characters. Write its French text without accents.
- Windows blocks PowerShell scripts by default. Commands for users must start with `powershell -ExecutionPolicy Bypass -File`.
- Keep downloads pinned and verified by SHA-256 before use.
- `test_release.py` checks exact passages in `setup.ps1`, `CONTRIBUTING.md` and `LEGAL.md`, along with links between documents. Run it after editing any of them.
- `README.md` and `README.fr.md` cover installation and first use only. Put details in `docs/user-guide.md` and `docs/user-guide.fr.md`, and inner workings in `ARCHITECTURE.md`.

## Before a commit

`release.py` requires the staged files to match the working copy exactly.

1. Run the full test suite.
2. Stage each reviewed file by name, without wildcards.
3. Review `git status --short` and `git diff --cached`.
4. Run `./.venv/Scripts/python.exe -B -X utf8 release.py`. Add `--bundle` to build the source ZIP in `local/public/` before a pull request or release.

The check covers the index and `main` only. It does not read commit messages or other branches, so review those yourself. Never push tags, mirrors or checkpoint refs.

Commit subjects are English sentences in the imperative, with no prefix: `Preview short texts and retry unchanged labels in multi-pass translations`.
