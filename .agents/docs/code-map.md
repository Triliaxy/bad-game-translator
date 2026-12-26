# Code map

Start from the task, then open only the files listed. For the role of every file, see the component table in [ARCHITECTURE.md](../../ARCHITECTURE.md#2-components).

## Where to look

| Task | Files | Tests |
| --- | --- | --- |
| Screens, buttons, navigation | `app.py` (class `App`), `panels.py` for the setup and names windows | `test_ui` |
| Look and scrolling | `ui_style.py` | `test_ui` |
| Mode descriptions, progress and error messages | `ui_text.py` | `test_ui` |
| Text formats, preserved tokens | `formats.py` | `test_bgt`, `test_sarc` |
| MSBT messages | `msbt.py` | `test_msbt`, `test_bgt` |
| SZS, SARC and Yaz0 archives | `sarc.py` | `test_sarc` |
| ZIP, Zstandard, safe paths | `archives.py` | `test_bgt` |
| RomFS discovery and language hints | `romfs.py` | `test_bgt`, `test_sarc`, `test_ui` |
| Options, language route, job identity, export | `bgt.py` (`Settings`, `route`, `model_run`, `execute`) | `test_bgt`, `test_quality` |
| M2M100 loading, sampling, device choice | `engine.py` | No dedicated tests |
| Batches, checkpoints, resume | `jobs.py` | `test_jobs`, `test_bgt` |
| Retries, loops, short labels, preview examples | `quality.py` | `test_quality` |
| Comedy routes and jury | `comedy.py` | `test_comedy` |
| Names and aliases | `glossary.py` | `test_comedy`, `test_jobs` |
| Qwen3 rewriting | `rewrite.py` | `test_rewrite` |
| Settings codes | `presets.py` | `test_ui`, `test_comedy` |
| Live demo | `demo.py` | `test_ui`, `test_bgt` |
| Hardware advice | `hardware.py` | `test_ui` |

Run the listed tests while you work, then the full suite before you commit. `test_ui` skips its window tests when no display is available, so check for skipped tests in the result.

## Hidden couplings

- **French messages are matched by code.** `bgt.py`, `comedy.py` and other modules raise errors and report progress in French. `ui_text.py` recognizes them by their opening words or separators and produces the English version. When you change or add one, update `diagnostic`, `ERRORS`, `progress_text` or `progress_detail` as well. An unmatched error only shows its exception type.
- **Some French strings are identifiers.** `ROMFS`, `PATCH` and `GENERIC` are values compared in code, not labels to translate.
- **Interface text is mostly inline.** `app.py` and `panels.py` use `t("français", "English")`. Always provide both.
- **Saved jobs are found by hash.** `model_run` and `quality_job` in `bgt.py` hash the settings that identify a job. Adding, removing or renaming one of these fields means existing jobs no longer resume. If you change how text is produced without changing these fields or `quality_version`, old checkpoints get mixed with new results. Decide which outcome is right and test resume.
- **Batch order matters.** Text order, batch size and `batch_seed` affect Chaos results. A refactor of `jobs.py` can change translations without failing.
- **Settings codes are shared between users.** Existing `BGT1-…` codes must still decode. `presets.py` rejects anything its pattern does not cover.
- **Model folders must match exactly.** An extra file in `local/model/` or `local/rewrite-model/` makes verification fail. Never write there.
