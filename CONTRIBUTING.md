# Contributing · Contribuer

[English](#english) · [Français](#français) · [Architecture](ARCHITECTURE.md#english) · [Architecture française](ARCHITECTURE.md#français) · [MIT License](LICENSE.md) · [Licence MIT](LICENSE.md)

## English

### Ways to contribute

Bug reports, documentation improvements, tests, interface translations and code changes are welcome. Use fictional data that reproduces the problem. Do not attach private files, real game dialogue or personal paths to a public issue or pull request.

Read the [architecture guide](ARCHITECTURE.md#english) and the [responsible-use notice](LEGAL.md#english) before changing imports, formats, models or exports.

### Licence and provenance

Contributors retain their copyright. By submitting an original contribution, you confirm that you have the right to submit it and agree to license it under the project’s [MIT License](LICENSE.md), together with the rest of the project. No copyright assignment or additional contributor licence agreement is required.

For third-party material, identify its author, source and licence before submitting it. The licence must permit the intended distribution and its copyright, licence and notice files must be preserved. Do not introduce copyleft, non-commercial or otherwise incompatible obligations without maintainer approval.

You are responsible for the provenance of your contribution. Automated checks cannot establish ownership or originality.

### Content that must not be submitted

Never commit or attach:

- games, ROMs, extracted assets, real game dialogue, mods or translation dictionaries derived from them;
- keys, certificates, credentials, tokens, personal email addresses or private links;
- local jobs, reports, crash dumps, screenshots or exports containing private or third-party text;
- model weights, virtual environments, compiled dependencies or executables; or
- personal data without a documented need and permission to publish it.

Use original fictional examples in tests and documentation. The release allowlist is a safety boundary, not a substitute for review.

### AI-assisted contributions

AI-assisted code or documentation is allowed when you have the right to submit it, have reviewed the result and can explain its provenance. Check for copied third-party code, incompatible licences, invented APIs and sensitive training or prompt data. Do not use a model to reproduce protected game text or to generate real game dialogue for the repository.

Issues, pull request descriptions, reviews and comments written by an AI agent for a user must say so on their first line. Agents must follow [AGENTS.md](AGENTS.md), which gives the wording.

### Pre-publication legal and privacy gates

A source-only ZIP is not clearance for binaries, models, mods or online services. Before public distribution, the maintainer must document and review:

- applicable publisher identification and data protection requirements, including how to handle requests from individuals whose data is processed;
- provenance and permission for every contribution, including AI-assisted material, and trademark clearance for the project name, logo and domains;
- the actual artifacts and their licences, including the M2M100 chain, Qwen3 Apache 2.0 notices, the Zstandard licence choice, NumPy bundled components, and ROCm/CUDA packages;
- the AI Act provider/article 50 analysis for each mode and output format;
- for any future game-specific example, asset, mod or output actually included or distributed, a separate rights review for that artifact. The source-only project itself includes no game or mod and does not maintain a game-by-game permission register; and
- any consumer, Cyber Resilience Act, DSA or other obligations triggered by the actual business and distribution model.

This checklist does not replace legal advice. Do not publish a compliance claim until the supporting evidence exists. `release.py` checks the index and history reachable from `main` only; every other branch, tag or ref intended for publication requires a separate review.

### Development setup

On 64-bit Windows, install PowerShell, [uv](https://docs.astral.sh/uv/) and the .NET Framework C# compiler, then run from the source folder:

```powershell
./setup.ps1
./.venv/Scripts/python.exe -B -X utf8 -m unittest -q
```

Use `./setup.ps1 -Engine Demo` to install Python dependencies including zstandard and download both M2M100 and Qwen3 for the live Comedy demo. The test suite simulates inference and checks the intermediate passes and the judge’s final choices. If M2M100 is already installed, you can add Qwen3 with `./setup-rewrite.ps1`. Setup is the only step that requires network access.

Common Python dependencies are declared in `requirements.in` and locked with hashes in `requirements.txt`. After changing them, regenerate and review the lock file, then check the licences of the affected packages. PyTorch and ROCm are installed separately by `setup.ps1` for the selected engine.

```powershell
uv --directory . pip compile requirements.in --python-version 3.12 --python-platform x86_64-pc-windows-msvc --generate-hashes --only-binary :all: --no-emit-package torch --no-header -o requirements.txt
uv --directory . pip install --python .venv/Scripts/python.exe --require-hashes --dry-run -r requirements.txt
```

### Coding rules

- Keep the desktop application offline: no telemetry, remote model loading or hidden network calls.
- Preserve original files, recognized tokens, identifiers, numbers and control codes.
- Bound archive sizes, entry counts, decompression ratios and processing time; reject unsafe paths, links and special files.
- Keep user interface text bilingual in `ui_text.py` and update both [user guides](docs/user-guide.md) when behavior changes, plus both README files if the quick start is affected.
- Add fictional regression tests for bug fixes and format changes.
- Keep generated files under `local/`; never install a mod into a game automatically.
- Document new formats, data flows and privacy effects in [ARCHITECTURE.md](ARCHITECTURE.md#english).

### Public-source allowlist

Every new public file must be added explicitly to both `.gitignore` and `PUBLIC` in `release.py`. Do not weaken the private-file rules to make a check pass. Stage the exact reviewed snapshot before running the release check:

```powershell
git add -- .gitignore README.md README.fr.md docs/user-guide.md docs/user-guide.fr.md AGENTS.md .agents/docs/code-map.md .agents/docs/files-and-release.md .agents/docs/github.md .github/PULL_REQUEST_TEMPLATE.md .github/ISSUE_TEMPLATE/bug_report.yml .github/ISSUE_TEMPLATE/config.yml .github/ISSUE_TEMPLATE/feature_request.yml LICENSE.md LEGAL.md CONTRIBUTING.md ARCHITECTURE.md requirements.in requirements.txt
git status --short
git diff --cached
./.venv/Scripts/python.exe -B -X utf8 -m unittest -q
./.venv/Scripts/python.exe -B -X utf8 release.py --bundle
```

Add each reviewed source file separately with `git add -- <path>`; do not use wildcards. Review `git status --short` and `git diff --cached` to ensure that no ignored or unintended file is staged. `release.py` compares the index, working sources, blobs reachable from `main` and the deterministic ZIP. It does not inspect other refs or replace manual secrets, licence and rights review; review any other ref separately before publishing it.

### Pull request checklist

- Explain the behavior change and its compatibility impact.
- Include fictional regression tests and update bilingual documentation.
- Run the full unit test suite and `release.py --bundle`.
- Review the staged diff, dependency licences and generated ZIP contents.
- Confirm that no game content, private output, credential or personal path is included.
- Do not push tags, mirror refs or local checkpoint refs; publication uses the reviewed `main` branch only.

Keep personal data, protected files, secrets and details of exploitable vulnerabilities out of public issues.

## Français

### Façons de contribuer

Les rapports de bogues, améliorations de documentation, tests, traductions d’interface et modifications du code sont bienvenus. Utilisez des données fictives qui reproduisent le problème. Ne joignez aucun fichier privé, dialogue réel de jeu ou chemin personnel à un ticket ou une pull request publique.

Lisez le [guide d’architecture](ARCHITECTURE.md#français) et la notice [d’utilisation responsable](LEGAL.md#français) avant de modifier les imports, formats, modèles ou exports.

### Licence et provenance

Les contributeurs conservent leurs droits d’auteur. En soumettant une contribution originale, vous confirmez avoir le droit de la soumettre et acceptez de la placer sous la [licence MIT](LICENSE.md) du projet, comme le reste du projet. Aucune cession de droits d’auteur ni licence de contributeur supplémentaire n’est exigée.

Pour tout élément tiers, indiquez son auteur, sa source et sa licence avant la soumission. La licence doit permettre la distribution envisagée et les mentions de droits d’auteur, de licence et les fichiers NOTICE doivent être conservés. N’introduisez aucune obligation copyleft, non commerciale ou incompatible sans l’accord du responsable.

Vous êtes responsable de la provenance de votre contribution. Les contrôles automatiques ne peuvent établir ni la propriété ni l’originalité.

### Contenus interdits

Ne commitez et ne joignez jamais :

- jeux, ROM, ressources extraites, dialogues réels, mods ou dictionnaires de traduction qui en dérivent ;
- clés, certificats, identifiants, jetons, adresses e-mail personnelles ou liens privés ;
- calculs locaux, rapports, dumps, captures ou exports contenant du texte privé ou tiers ;
- poids de modèles, environnements virtuels, dépendances compilées ou exécutables ; ou
- données personnelles sans justification et autorisation de publication.

Utilisez des exemples fictifs originaux dans les tests et la documentation. La liste blanche de publication ne remplace pas la relecture humaine.

### Contributions assistées par IA

Le code ou la documentation assistés par IA sont acceptés si vous avez le droit de les soumettre, si vous avez relu le résultat et si vous pouvez en expliquer la provenance. Recherchez le code tiers copié, les licences incompatibles, les API inventées et les données sensibles dans les prompts. N’utilisez pas un modèle pour reproduire des textes protégés ou générer de vrais dialogues de jeu destinés au dépôt.

Les issues, descriptions de pull request, relectures et commentaires rédigés par un agent IA pour le compte d’un utilisateur doivent le signaler dès la première ligne. Les agents doivent suivre [AGENTS.md](AGENTS.md), qui donne la formulation.

### Conditions juridiques et de confidentialité avant publication

Un ZIP contenant uniquement des sources ne valide ni les binaires, ni les modèles, ni les mods, ni les services en ligne. Avant toute distribution publique, le responsable doit documenter et examiner :

- les obligations d’identification de l’éditeur et de protection des données applicables, y compris le traitement des demandes des personnes concernées ;
- la provenance et l’autorisation de chaque contribution, y compris les éléments assistés par IA, ainsi que la disponibilité des marques pour le nom, le logo et les domaines du projet ;
- les artefacts réels et leurs licences, notamment la chaîne M2M100, les notices Apache 2.0 de Qwen3, le choix de licence Zstandard, les composants intégrés de NumPy et les paquets ROCm/CUDA ;
- l’analyse du fournisseur et de l’article 50 du règlement IA pour chaque mode et format de sortie ;
- pour tout exemple, ressource, mod ou résultat propre à un jeu effectivement inclus ou distribué à l’avenir, une revue distincte des droits sur cet artefact. Le projet limité aux sources ne contient aucun jeu ou mod et ne tient aucun registre d’autorisations jeu par jeu ; et
- les éventuelles obligations relatives aux consommateurs, au Cyber Resilience Act, au DSA ou à d’autres textes selon le modèle économique et de distribution réel.

Cette liste ne remplace pas un avis juridique. Ne publiez aucune affirmation de conformité sans preuves à l’appui. `release.py` contrôle uniquement l’index et l’historique accessible depuis `main` ; toute autre branche, étiquette ou ref destinée à être publiée exige une revue séparée.

### Préparation du développement

Sous Windows 64 bits, installez PowerShell, [uv](https://docs.astral.sh/uv/) et le compilateur C# du .NET Framework, puis lancez depuis le dossier des sources :

```powershell
./setup.ps1
./.venv/Scripts/python.exe -B -X utf8 -m unittest -q
```

Utilisez `./setup.ps1 -Engine Demo` pour installer les dépendances Python, dont zstandard, et télécharger M2M100 et Qwen3 pour la démo Comédie en direct. Les tests simulent l’inférence et vérifient les passages intermédiaires et les choix du jury. Si M2M100 est déjà installé, vous pouvez ajouter Qwen3 avec `./setup-rewrite.ps1`. Seule la préparation nécessite le réseau.

Les dépendances Python communes sont déclarées dans `requirements.in` et verrouillées avec empreintes dans `requirements.txt`. Après modification, régénérez et relisez le verrou, puis vérifiez les licences des paquets concernés. PyTorch et ROCm sont installés séparément par `setup.ps1` selon le moteur choisi.

```powershell
uv --directory . pip compile requirements.in --python-version 3.12 --python-platform x86_64-pc-windows-msvc --generate-hashes --only-binary :all: --no-emit-package torch --no-header -o requirements.txt
uv --directory . pip install --python .venv/Scripts/python.exe --require-hashes --dry-run -r requirements.txt
```

### Règles de développement

- Gardez l’application de bureau hors ligne : télémétrie, chargement distant de modèle et appels réseau cachés sont interdits.
- Préservez les fichiers originaux, balises reconnues, identifiants, nombres et codes de contrôle.
- Bornez les tailles d’archives, nombres d’entrées, taux de décompression et temps de traitement ; refusez les chemins, liens et fichiers spéciaux dangereux.
- Gardez les textes d’interface bilingues dans `ui_text.py` et mettez à jour les deux [guides d’utilisation](docs/user-guide.fr.md) lors d’un changement de comportement, ainsi que les deux README si le démarrage rapide est concerné.
- Ajoutez des tests de régression fictifs pour les corrections et les formats.
- Gardez les fichiers générés dans `local/` ; n’installez jamais automatiquement un mod dans un jeu.
- Documentez les nouveaux formats, flux de données et effets sur la confidentialité dans [ARCHITECTURE.md](ARCHITECTURE.md#français).

### Liste blanche des sources publiques

Chaque nouveau fichier public doit être ajouté explicitement à `.gitignore` et à `PUBLIC` dans `release.py`. N’affaiblissez jamais les règles de fichiers privés pour faire passer un contrôle. Indexez l’instantané exact relu avant le contrôle de publication :

```powershell
git add -- .gitignore README.md README.fr.md docs/user-guide.md docs/user-guide.fr.md AGENTS.md .agents/docs/code-map.md .agents/docs/files-and-release.md .agents/docs/github.md .github/PULL_REQUEST_TEMPLATE.md .github/ISSUE_TEMPLATE/bug_report.yml .github/ISSUE_TEMPLATE/config.yml .github/ISSUE_TEMPLATE/feature_request.yml LICENSE.md LEGAL.md CONTRIBUTING.md ARCHITECTURE.md requirements.in requirements.txt
git status --short
git diff --cached
./.venv/Scripts/python.exe -B -X utf8 -m unittest -q
./.venv/Scripts/python.exe -B -X utf8 release.py --bundle
```

Ajoutez chaque source relue séparément avec `git add -- <chemin>` ; n’utilisez pas de joker. Vérifiez `git status --short` et `git diff --cached` pour vous assurer qu’aucun fichier ignoré ou involontaire n’est indexé. `release.py` compare l’index, les sources, les blobs accessibles depuis `main` et le ZIP déterministe. Il n’inspecte pas les autres refs et ne remplace pas la revue manuelle des secrets, licences et droits ; relisez séparément toute autre ref avant de la publier.

### Liste de contrôle d’une pull request

- Expliquez le changement de comportement et son impact de compatibilité.
- Ajoutez des tests fictifs et mettez à jour la documentation bilingue.
- Exécutez tous les tests unitaires et `release.py --bundle`.
- Relisez le diff indexé, les licences des dépendances et le contenu du ZIP.
- Confirmez l’absence de contenu de jeu, sortie privée, identifiant ou chemin personnel.
- Ne poussez ni tags, ni refs en miroir, ni refs locales de checkpoint ; la publication utilise uniquement la branche `main` relue.

Ne publiez ni données personnelles, ni fichiers protégés, ni secrets, ni détails de failles exploitables dans les tickets publics.
