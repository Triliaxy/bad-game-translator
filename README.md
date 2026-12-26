<img src="assets/icon.svg" width="56" height="56" alt="">

# Bad Game Translator

**English** · [Français](README.fr.md)

Send a game's text through several languages and see what survives the trip. Bad Game Translator (BGT) runs on your computer, previews the result and creates replacement files without touching the originals. The interface is available in English and French.

> Only use game content you have permission to copy, translate and modify. BGT includes no games, keys or decryption features. [Responsible use](LEGAL.md#english)

## Quick start

There is no prebuilt download yet. A single command installs everything and builds the app.

### 1. Check your computer

You need 64-bit Windows 10 or 11 and an internet connection for setup. Choose a version based on your hardware:

| Version | What you get | With a GPU | Without a GPU |
| --- | --- | --- | --- |
| **Full** | All modes, including Comedy and the live demo | 16 GB RAM, 12 GB VRAM | 32 GB RAM, very slow |
| **Light** | Standard and Chaos modes | 8 GB RAM, 4 GB VRAM | 8 GB RAM |

Allow about 25 GB of free disk space for the full version. These figures are estimates.

### 2. Install uv

[uv](https://docs.astral.sh/uv/) installs Python and the dependencies for you. Open PowerShell and run:

```powershell
winget install --id=astral-sh.uv -e
```

Then **close PowerShell** so that the next window can find uv.

### 3. Download BGT

On the [project page](https://github.com/Triliaxy/bad-game-translator), select **Code → Download ZIP**. Extract it to a folder you can write to, such as Documents.

### 4. Build

Open the extracted folder, the one containing `setup.ps1`. Right-click an empty area and choose **Open in Terminal**, or type `powershell` in the File Explorer address bar. Run the command for your graphics card:

```powershell
# NVIDIA
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Engine CUDA -WithQwen

# AMD (ROCm-compatible card)
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Engine ROCm -WithQwen

# No compatible card
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Engine CPU -WithQwen
```

For the light version, remove `-WithQwen`. The full version downloads about 10 GB of models, plus the dependencies. Setup is complete when you see `OK - Lancez / Start BadGameTranslator.exe`.

### 5. Launch

Double-click **BadGameTranslator.exe** or run:

```powershell
.\BadGameTranslator.exe
```

Keep the `.exe` in this folder, as it needs the files around it. BGT now works offline.

## First translation

With the full version, click **Start live demo** to see BGT at work without any game files. To translate your own:

1. Choose **RomFS folder** for an extracted game, or **Files and archives** for individual files. Select your texts and click **Check and continue**.
2. Under **New translation**, choose the languages and mode, then click **Review settings**.
3. Click **Try examples** for a preview, then **Translate & create mod** or **Translate & export**.
4. Click **Open results**. Back up your game data before installing the files yourself.

BGT reads TXT, JSON, CSV, TSV, MSBT, SZS/SARC and ZIP. It does not open XCI, NSP or other game images. [See formats and limits](docs/user-guide.md#formats-and-limits)

## Troubleshooting

| Problem | Solution |
| --- | --- |
| `uv missing` | Open a new PowerShell window and try again. |
| Setup was interrupted | Run the same command again. Completed downloads are kept. |
| Out of memory | Lower **Texts per batch** in **Advanced settings**, or use Chaos without rewriting. |
| The app does not start | Run `.\.venv\Scripts\python.exe -X utf8 app.py` to see the error. |

## Learn more

- [User guide](docs/user-guide.md): modes, seeds, names, menus, formats and limits
- [Architecture](ARCHITECTURE.md#english): how BGT works
- [Contributing](CONTRIBUTING.md#english): development setup and tests

BGT's code is released under the [MIT License](LICENSE.md). Game content has separate rights.
