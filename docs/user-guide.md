# User guide

**English** · [Français](user-guide.fr.md) · [Back to README](../README.md)

New to BGT? Start with the [quick start](../README.md#quick-start). This guide helps you go further. For the inner workings, see [Architecture](../ARCHITECTURE.md#english).

**Contents**

- [Choose a mode](#choose-a-mode)
- [Translate your files](#translate-your-files)
- [Pause, resume and reuse](#pause-resume-and-reuse)
- [Comedy mode](#comedy-mode)
- [Chaos seed](#chaos-seed)
- [Local rewrite](#local-rewrite)
- [Menus and short texts](#menus-and-short-texts)
- [Check the results](#check-the-results)
- [Share your settings](#share-your-settings)
- [Formats and limits](#formats-and-limits)
- [Setup options](#setup-options)
- [Live demo](#live-demo)
- [Keyboard shortcuts](#keyboard-shortcuts)

## Choose a mode

| Mode | What it does | Needs Qwen3 |
| --- | --- | --- |
| **Standard** | Picks the most likely translation on every pass. The steadiest mode. | No |
| **Chaos** | Picks among likely words at random on intermediate passes. | No |
| **Comedy** | Tries several routes, then Qwen3 picks a translation for each line. | Yes |

A **pass** is one translation from one language to the next. The return to the final language counts as a pass, so five passes means four intermediate languages. You can choose 1 to 100 passes, or 2 to 100 in Comedy. With a single pass, Standard and Chaos translate directly.

By default, BGT uses 5 passes, French as the final language and 24 texts per batch. It selects **Comedy** if Qwen3 is installed and **Chaos** otherwise.

## Translate your files

1. **Choose the source.**
   - **RomFS folder**: open the extracted `romfs` folder of a single game, its direct parent or one of its subfolders. **Quick selection…** suggests folders and languages based on file paths. Click rows to adjust the selection.
   - **Files and archives**: open a single file, an archive or a folder of texts.
2. **Check the selection.** Keep files in a single language and leave out scripts and configuration files. For JSON, CSV and TSV, check the key or column that contains the text. Click **Check and continue**.
3. **Confirm your rights.** BGT asks once per source that you are allowed to use the files, then again before export.
4. **Choose the settings.** Check the detected source language, choose the final language and mode, then click **Review settings**.
5. **Preview.** **Try examples** compares a few originals with their translations.
6. **Export.** Start the full run, then click **Open results**.

Each export gets its own folder in `local/results/`:

| Item | Contents |
| --- | --- |
| `export/Bad Game Translator/romfs/` | The mod, if you chose **RomFS mod**. Original paths are kept: `romfs/Data/fr/menu.json` stays at `Data/fr/menu.json`. |
| `export/patch/` | The files, if you chose **Translated files**. Paths are relative to the selected source. |
| `traductions.json` | Every original text with its translation |
| `bilan.json` | The quality report |

BGT never installs anything into a game. Back up your data and check how the text looks in the game. Keep the `local/` folder private, as it can contain original game text.

## Pause, resume and reuse

- **Pause** takes effect after the current batch. **Resume** continues the run.
- **After closing BGT**, select the same files and settings, including the seed and number of texts per batch. Finished batches are reused automatically.
- **To rebuild files without translating again**, choose **Use saved translations** and select a `traductions.json` that matches your texts. Leave rewriting off to keep the text exactly as saved.

## Comedy mode

Several routes translate each text. Qwen3 then grades the results and picks one without rewriting it.

| Profile | Routes per text | Good for |
| --- | --- | --- |
| **Quick · 1** | 1 Chaos | A fast run with a simple readability check |
| **Balanced · 3** | 1 steady + 2 Chaos | A shorter run with some choice |
| **Comedy · 5** | 1 steady + 4 Chaos | The default, also used by the demo |
| **Max · 8** | 1 steady + 7 Chaos | The widest choice and the longest run |

More routes mostly mean more time and disk space. In **Advanced settings**, you can adjust how much humor, fluency, resemblance, novelty and variety count, from 0 to 5. The ranking is subjective, and resemblance compares words rather than meaning.

### Keep names consistent

BGT detects recurring names and gives each one the same alias throughout the game. If Alice becomes Aline, Princess Alice becomes Princess Aline.

| Recurring names | Effect |
| --- | --- |
| **Detect and use dictionary** | Detects names and applies your saved aliases |
| **Dictionary only** | Applies every saved alias, with no detection |
| **Translate freely** | Lets names change from line to line |

Click **Edit names** to add, lock or reroll an alias. Detection relies on capital letters and can make mistakes, so check the list. Grayed-out entries are saved but ignored by automatic detection.

<details>
<summary>How the selection and names work</summary>

- Qwen3 rereads potential jokes without seeing its first grade, then compares finalists in both orders. It can use the two previous lines as context. Broken wording or a single odd word can lower the score.
- **Max · 8** compares up to three finalists. **Quick · 1** has no head-to-head comparison.
- Below eight passes, new names get extra eight-pass routes: one with **Balanced · 3**, three with **Comedy · 5** and **Max · 8**. Dialogue keeps the number of passes you chose. Saved names need no extra work.
- Translations longer than three words can inspire an alias but are never used as is.
- Numeric markers protect names during translation. If a marker is lost, added or duplicated, the line restarts from its last valid version. Only candidates in the final language with every marker intact can be selected.
- If no candidate is suitable, BGT can keep the original line with its aliases. This happens more often on long routes.
- Dictionaries are saved in `local/glossaries/` for each source and language pair. Candidates, grades and votes are in `variantes.json`, next to the export.

</details>

## Chaos seed

The seed is the number that sets the language route and random choices. It is shown in **Advanced settings**.

- **For a different result**, click **New seed**.
- **To repeat a run**, use the same seed, files and settings. Hardware, software versions and the number of texts per batch can still change the result.
- **To keep an exact result**, reuse its `traductions.json` with rewriting off.

For new texts, BGT draws a random seed. If it finds an earlier Chaos run of the same texts, it suggests that run's seed so you can resume. Older runs used 8 texts per batch by default.

With at least three passes and a final language other than English, the second-to-last Chaos pass always goes through English.

## Local rewrite

In **Standard** and **Chaos**, Qwen3 can tidy up awkward sentences after translation. Choose **After translation → Local rewrite**, or **Keep result** to skip this step. When Qwen3 is installed, rewriting is selected by default for new translations.

Qwen3 is asked to keep unusual ideas without adding jokes. The meaning can still change, so review important lines. If a rewrite is invalid, repetitive or cut off, BGT keeps the translation. You can also rewrite saved translations by setting their final language.

## Menus and short texts

BGT treats texts of up to four words and 48 characters as short, such as buttons and menu entries. For some scripts without spaces, the limit is 12 characters.

- **Try short texts** previews up to three of them.
- With at least two passes, Standard and Chaos look for an alternative when a label has barely changed.
- With **Local rewrite**, Qwen3 can also suggest a short, playful version that aims to keep the action and numbers.
- For French and English, BGT detects some reversed actions and missing negations.

If no alternative works, the original label may stay. Check the meaning and available space in the game.

## Check the results

The preview shows up to three complete sentences, or excerpts if there are none. The full run can give different translations because texts are grouped differently.

BGT retries empty, repetitive or truncated translations up to three times. If that fails, it keeps the last usable version, sometimes in another language. The summary and `bilan.json` report these cases:

- **Fallbacks and retries** show where the model struggled.
- **`hors_cible`** counts texts left in another language.
- **`stats.short`** counts the short texts that changed.
- **Texts that reached the 96-token limit** may be cut off.

These checks can miss a repetition or flag a deliberate one.

## Share your settings

On the review page, click **Copy settings code**. On another computer, open your own files and choose **New translation → Import code**.

For example, `BGT1-fr-fr-5-chaos-8-104729` means French to French, five Chaos passes, 8 texts per batch and seed 104729.

The code contains settings only: no text, names, file paths or hardware details. BGT copies it to the clipboard and sends nothing online.

## Formats and limits

| Format | Supported content |
| --- | --- |
| TXT | UTF-8, one text per line |
| JSON | One text key in objects, or `*` for a simple dictionary |
| CSV and TSV | One column with a header. CSV uses commas or semicolons. |
| MSBT | UTF-16LE with LBL1 and TXT2 |
| SZS / SARC / Yaz0 | MSBT files inside the archive, or a single compressed MSBT |
| ZIP and Zstandard | Stored or Deflate ZIP, or a single file such as `menu.txt.zst` |
| RomFS | An extracted, readable folder. Formats can be mixed. |

**Not supported:** XCI, NSP and other game images, encrypted archives, nested archives and text inside images. BGT does not repaginate dialogue. Compatibility depends on each game.

**Preserved:** tokens such as `{player}`, `%02d` and `$coin`, icons and MSBT commands. If the model invents a token, BGT can keep the original text. Check game-specific scripts yourself. JSON formatting and CSV quotes may change.

If JSON keys or column names differ between files, translate them in separate selections.

### SZS and SARC archives

Under **RomFS folder**, choose the root of the extracted game, then use **Quick selection…** to pick a region such as **French · EUfr**. To open a single archive, use **Files and archives** with the MSBT format.

BGT rebuilds each archive under its original name, keeps the other resources and reads the result back. The file size can change.

<details>
<summary>Size limits</summary>

| Item | Maximum |
| --- | --- |
| Candidate files | 4,096 |
| Directory entries scanned | 100,000 |
| Single file | 16 MiB |
| Total extracted or selected | 128 MiB |
| ZIP file | 128 MiB, with a compression ratio of 200 per entry |
| SZS / SARC archive | 4,096 entries, 1 MiB index, 16 MiB before and after decompression |

</details>

## Setup options

**Install.cmd** guides you through setup. It can install uv, then asks for your graphics card and whether to include Qwen3. Close BGT first. The **Setup** button in BGT shows what is installed and can open it for you.

From PowerShell, add options to `powershell -ExecutionPolicy Bypass -File .\setup.ps1`:

| Option | Effect |
| --- | --- |
| `-Engine CUDA` | NVIDIA, CUDA 12.8 |
| `-Engine ROCm` | Compatible AMD cards, ROCm 7.2.1 |
| `-Engine CPU` | No graphics card |
| `-Engine Existing` | Keeps the PyTorch version you prepared |
| `-Engine Auto` | Default. Keeps an existing PyTorch, otherwise installs the CPU version. |
| `-WithQwen` | Adds Qwen3, about 8 GB |
| `-CheckOnly` | Checks the installation offline. Add `-WithQwen` to include Qwen3. |

To add Qwen3 later, run `powershell -ExecutionPolicy Bypass -File .\setup-rewrite.ps1`, then restart BGT.

**If memory runs low**, set **Texts per batch** to 1–4 in **Advanced settings**, or use Chaos without rewriting. If you have several graphics cards, BGT picks the compatible one with the most memory.

<details>
<summary>Measurements and download checks</summary>

- The hardware figures in the README are estimates with some headroom. In a Comedy test on an AMD card with five routes and 99 texts, PyTorch reserved up to 9 GiB. On CPU, memory use peaked at 18.9 GiB with three texts.
- Downloads come from pinned addresses and are checked against SHA-256 hashes. Engine files stay in `local/setup/` and take up extra disk space.
- After setup, BGT runs offline without telemetry.

</details>

## Live demo

The demo needs Qwen3 but no game files. It translates four sentences along five routes of five passes, using the **Comedy · 5** profile.

1. Choose the interface language, which is also the language of the sentences, then click **Start live demo**.
2. Select a route and a completed pass to follow the changes. **Judge’s picks** shows the final selection and where each translation came from.
3. **Stop** ends the demo after the current batch. **Run again** uses a new seed.

The demo leaves your projects and settings untouched.

## Keyboard shortcuts

| Key | Action |
| --- | --- |
| **Tab** / **Shift + Tab** | Move between controls |
| **Space** | Activate a button |
| **←** / **→** | Switch modes |
| **Escape** | Close the setup or names window |
