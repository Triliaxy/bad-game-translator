# Agent instructions

Bad Game Translator (BGT) is an offline Windows desktop app (Python 3.12, Tkinter) that sends game text through several languages with M2M100, optionally judges or rewrites it with Qwen3, and writes replacement files. All source files sit in the repository root.

## Disclose agent-written messages

Every issue, pull request description, review and comment that you write for a user must say so. Start the message with one of these lines, matching its language:

```markdown
> 🤖 Written by an AI agent (<agent name>) on behalf of <user>.
> 🤖 Rédigé par un agent IA (<nom de l’agent>) pour le compte de <utilisateur>.
```

This also applies to short replies and when the message is posted from the user's own account. Keep the line when you edit the message.

## Always

- **Keep `local/` private.** It holds the user's game text, translations, saved jobs and models. Never commit, quote or upload its contents, and do not delete or rewrite anything there unless asked. Use invented text in tests, examples, issues and pull requests.
- **Keep the app offline.** Only the setup scripts may use the network.
- **Never modify source game files** or install a mod into a game.
- **Declare every new, renamed or removed file.** Git ignores undeclared files, and the release check rejects them. Read [files and release](.agents/docs/files-and-release.md) first.
- **Keep both languages in step.** Interface text and user documentation exist in English and French. The French interface says *tu*, the French documentation says *vous*.
- Commit, push or post on GitHub only when the user asks for it.

## Commands

Run from the repository root, in PowerShell:

```powershell
# One test module, a few seconds
./.venv/Scripts/python.exe -B -X utf8 -m unittest -q test_jobs

# Full suite, about a minute, mostly test_ui
./.venv/Scripts/python.exe -B -X utf8 -m unittest -q

# Build the interface once in each language, then exit
./.venv/Scripts/python.exe -B -X utf8 app.py --check
```

Tests simulate the models, so they need no GPU or model files. Without `.venv`, ask before running `setup.ps1`: it downloads several gigabytes.

## Read when relevant

| Before you… | Read |
| --- | --- |
| Change Python code | [Code map](.agents/docs/code-map.md): where to look, which tests to run, hidden couplings |
| Add, rename or remove a file, edit a setup script, commit or prepare a release | [Files and release](.agents/docs/files-and-release.md) |
| Write an issue, a pull request, a review or a comment | [GitHub](.agents/docs/github.md) |
| Change imports, formats, models, exports or saved data | [ARCHITECTURE.md](ARCHITECTURE.md#english): data flows, `local/` contents, security boundaries |
| Contribute any change | [CONTRIBUTING.md](CONTRIBUTING.md#english): licence, provenance, coding rules and checklist |

`ARCHITECTURE.md` and `CONTRIBUTING.md` are bilingual. The French half repeats the English one, so read only one, but update both.
