# Architecture and data flows · Architecture et flux de données

[English](#english) · [Français](#français) · [User guide](docs/user-guide.md) · [Guide français](docs/user-guide.fr.md) · [Contributing](CONTRIBUTING.md#english) · [Contribuer](CONTRIBUTING.md#français)

## English

### 1. Purpose and boundaries

Bad Game Translator (BGT) is a local Windows desktop wizard for sending text through one or more languages, reviewing the result and writing replacement files without changing the originals. The interface uses Python and Tkinter. Translation and optional rewriting run locally with M2M100 and Qwen3; setup is the only phase that downloads software or models.

BGT does not decrypt games, accept game images, install mods automatically, paginate dialogue or verify in-game rendering. It processes only manually selected, already readable resources. Game content and generated mods can remain protected; see [Responsible use](LEGAL.md#english).

### 2. Components

| File | Responsibility |
| --- | --- |
| `Launcher.cs`, `build.ps1` | Build and run the Windows launcher. It locates `.venv/Scripts/pythonw.exe` and `app.py`, starts Python with `-E -s -B -X utf8`, waits for exit and optionally supports `--check`. |
| `app.py` | Tkinter wizard, three stages (Source, Translation, Preview & export), form validation, language switch, background worker, event queue, pause/close handling, clipboard and result opening. |
| `ui_style.py` | Shared Tk theme, icons, scrollable views and keyboard focus tracking for the wizard and dialogs. |
| `ui_text.py` | Language names, bilingual interface copy, diagnostics, progress messages and the `local/interface.txt` preference. Unknown errors are reduced to an exception type rather than exposing arbitrary paths or text. |
| `demo.py` | Four sample sentences per interface language, a live Comedy session with a fresh seed, pass history and Qwen3 selections. |
| `presets.py` | Validates BGT1 codes including optional Qwen3 and Comedy settings. No dictionary entries are shared. |
| `comedy.py`, `glossary.py` | Run seeded routes sequentially, check name markers and select among existing results with a cached local Qwen3 judge. A separate name prompt can suggest new aliases. |
| `hardware.py`, `panels.py`, `Install.cmd` | Offline RAM and PyTorch device probe, setup and name dialogs, optional interactive Windows installer. Online setup runs separately after closing the app. |
| `archives.py` | Safe directory traversal, path and link checks, reserved-name filtering, bounded ZIP/Zstandard reading and temporary extraction. |
| `romfs.py` | Finds the selected RomFS root and scope, lists candidates, suggests language hints and validates the user's exact selection. |
| `formats.py` | Common document abstraction for TXT, JSON, CSV, TSV, MSBT and packed MSBT. Protects tokens, reserved fields and spreadsheet cells, transforms text and reads exports back. |
| `msbt.py` | Reads and writes little-endian UTF-16LE MSBT sections, including LBL1 labels and TXT2 messages. Preserves binary control records and verifies that non-TXT2 sections remain unchanged. |
| `sarc.py` | Bounded Yaz0 decoding/encoding and SARC 1.0 directory parsing. Rebuilds archives while preserving other members, metadata, ordering and alignment, then reads the result back. |
| `bgt.py` | Main orchestration: settings, input checks, M2M100 manifest verification, language routes, seeds, corpus and job identities, preview/export flow, short-text handling and final output. |
| `engine.py` | Offline Hugging Face configuration, CPU/CUDA/ROCm selection, local M2M100 loading, Chaos sampling, neighbor context and generation options. |
| `jobs.py` | Batch ordering, per-pass checkpoints, atomic JSON writes, progress reports, pause handling, retries and compatible resume/inheritance. |
| `quality.py` | Example selection, short-text detection, neighbor collection, loop and truncation checks, retries, label validation, number/negation/opposite-action guards and fixed label variants. |
| `rewrite.py` | Qwen3 manifest and hashes, offline loading, prompts, output cleaning, deterministic generation, batch splitting and the SQLite rewrite cache. |
| `setup.ps1`, `setup-rewrite.ps1` | Online installation of Python packages and model files, hash verification and launcher build. |
| `requirements.in`, `requirements.txt` | Direct common requirements and the hashed Windows/Python 3.12 lock file. Torch is resolved for shared dependencies but installed separately by `setup.ps1` for the selected engine. |
| `release.py` | Public-file allowlist, working/index/history checks and deterministic source ZIP creation. |
| `test_*.py` | Fictional regression tests for formats, archives, jobs, quality, rewriting, UI and release checks. |

### 3. End-to-end processing

#### 3.1 Startup and demo

1. The launcher starts `app.py` in the source directory. `App` reads `local/interface.txt`, detects whether the Qwen3 file set is present and initializes the form.
2. **Start live demo** requires M2M100 and Qwen3 and uses the same hardware recommendations as **Comedy**. If Qwen3 is missing, BGT directs the user to **Setup**. The session takes four independent sentences in the current interface language (English or French) and draws a fresh seed.
3. A worker calls `comedy.run` offline in preview mode with name memory and context disabled. M2M100 runs five routes in sequence, one steady and four Chaos. Each route takes five passes including the return to the starting language. Qwen3 judges the eligible results for each sentence without rewriting them.
4. The UI queue delivers each pass in input order with the retained language codes. Users can review any completed pass on any route and the final selection. The temporary directory holds the checkpoints and jury database until completion, stop or error. The demo skips import and export and leaves project settings, saved seeds and jobs untouched.

#### 3.2 Import and validation

1. The user manually selects a file, directory, archive or extracted RomFS root. Game images and nested RomFS selections are rejected.
2. `archives.py` rejects links, junctions, special files, unsafe paths, reserved names, encrypted ZIP entries and excessive sizes or compression ratios. ZIP and Zstandard inputs are read into a temporary private directory.
3. `romfs.py` or `formats.py` loads only supported resources. JSON duplicate keys, ambiguous CSV columns, invalid UTF-8 and malformed MSBT/SARC structures are rejected.
4. `formats.segment` separates translatable text from recognized tokens such as `{player}`, `%02d`, `$coin`, control characters and private-use icons. Nested placeholder syntax is treated as opaque. Spreadsheet formulas are not translated.
5. Distinct text segments are collected in first-occurrence order. `quality.Neighbors` keeps up to two nearby strings from the same file for short-text context, and `quality.examples` selects up to three representative sentences for preview.

#### 3.3 Translation and quality control

1. `bgt.execute` validates the settings and chooses **inspect**, **preview** or **export**. A new Chaos run receives a random seed; Standard and single-pass runs use the reference seed.
2. `bgt.route` builds the language sequence. With at least three Chaos passes and a final language other than English, English is placed on the penultimate pass. The final pass always targets the requested language.
3. `bgt.model_run` verifies every M2M100 file and the revision, loads the tokenizer and model with `local_files_only=True`, and selects CPU or the compatible GPU with the most memory in automatic mode.
4. `jobs.process` sorts each pass by text length, splits it into batches and derives a batch seed from the project seed, pass and batch position. Batch composition can therefore change results.
5. `engine.py` runs M2M100 with a 96-token generation limit. Standard uses deterministic decoding. Chaos samples likely tokens on intermediate passes. Up to two neighbor strings can influence encoder states on the first pass without becoming decoder input.
6. `quality.checked_batch` retries empty, repetitive or truncated rows with stronger constraints. If all attempts fail, the previous usable value and its language are retained and counted as a fallback. Short labels can receive up to four beam candidates on the last pass.
7. Label checks compare numbers and detect some negations and opposite actions in French and English. Fixed alternatives and optional Qwen3 label rewriting can still change wording; these checks are not a general semantic proof.

Comedy keeps the original input batches for its main routes. For unsaved names or an explicit reroll, `comedy.name_plans` can replace up to three short results in the name prompt with 8-pass Chaos translations. They share the M2M100 session, run before Qwen3 and have separate checkpoints. Only results that reached the requested language can inform the name prompt. These routes never enter dialogue selection or demo history. The report lists them under `stats.name_routes` and counts the names involved in `stats.extra_names`.

#### 3.4 Optional Qwen3 rewriting

1. If the complete Qwen3 file set is present at startup, the wizard defaults to **Comedy** with Qwen3 judging. Switching to Standard or Chaos initially selects **Local rewrite**. Without Qwen3, the wizard starts in **Chaos** with **Keep result** and downloads nothing.
2. Before inference, `rewrite.verify_model` checks every pinned file, including the upstream license. The model and tokenizer load locally with offline Hugging Face flags and safetensors.
3. Full dialogue prompts ask for grammatical cleanup while preserving meaning and unusual wording. Short-label prompts request a concise variant while preserving action, negation, direction and digits. The French short-label prompt also requests a playful, amusing style, and some fixed French/English alternatives are humorous. Generated text is not trusted as instructions.
4. Outputs are normalized and rejected for commentary, control sequences, repetition, truncation, unsafe prefixes, invalid labels or missing end-of-sequence generation. Rejected output falls back to the draft.
5. Generation is deterministic, limited to 128 new tokens and 1,024 input tokens per batch row. Large batches are split; CUDA out-of-memory errors trigger smaller splits. Completed edits are cached in `local/jobs/rewrite.sqlite3` under a hash of the revision, limit, target and prompt.

#### 3.5 Export and read-back

1. Before export, the UI warns that output can contain original and protected text and asks the user to confirm their rights.
2. `check_generated` restores the source for empty values, invented tokens or spreadsheet formulas. The selected mapping must cover exactly the source segments when reusing a JSON dictionary.
3. Files are written beneath a new temporary `local/results/.en-cours-*` directory. RomFS mode preserves paths under `export/Bad Game Translator/romfs/`; file mode uses `export/patch/`.
4. MSBT output is decoded again and compared. SARC/Yaz0 output is decompressed and rebuilt data is compared member by member. Other archive resources are preserved, so they can also be copied into the mod.
5. `traductions.json` and `bilan.json` record the mapping and quality statistics. After successful writing, the temporary directory is renamed to `local/results/BGT-*`. BGT never installs the result into a game.

### 4. Resume and determinism

- `corpus_id` hashes the ordered source texts. Job identity also covers settings, seed, model hash, language route, batch size, preview flag, device/software metadata and context hash.
- Each completed batch is stored as JSON under a pass directory. `progression.json` records the completed prefix and quality counters. `run.lock` prevents concurrent use of the same job.
- JSON checkpoints are written to a temporary file and replaced atomically, with retries for transient permission errors.
- Pause takes effect after the current batch. Resume requires the same ordered texts and compatible settings, including seed and batch size. Previews are separate and are never reused as full runs. A compatible full run can inherit a completed prefix from an older job without modifying it.
- Chaos controls the language route and random draws; batch size, hardware, library versions and input order can change output. Normal final generation and Qwen3 rewriting are deterministic.
- Reusing `traductions.json` requires an exact key match. Keep rewriting disabled when exact reuse of the saved translated text is required; file formatting can still change.

### 5. Local data map

Everything under `local/` is ignored by Git and must be treated as private unless it is the explicitly reviewed source ZIP in `local/public/`.

| Path | Contents and privacy impact |
| --- | --- |
| `local/interface.txt` | Interface language, `fr` or `en`. |
| `local/chaos-seed.json` | Last Chaos seed used for a new run. |
| `local/model/` | Seven pinned M2M100 files plus `revision.txt`. Verified during setup and before each model run. |
| `local/rewrite-model/` | Nine pinned Qwen3 files, including the upstream `LICENSE`. Names and non-empty files are checked at startup; all hashes are checked before inference. |
| `local/setup/` | Cached CPU, CUDA or ROCm engine artifacts. Every existing file is SHA-256 verified before reuse or installation; ignored by Git and excluded from source bundles. The ROCm set requires about 2.19 GB. |
| `local/jobs/<identity>/manifest.json` | Settings, seed, model hash, language route, Torch version, GPU name, batch size, corpus and context hashes. |
| `local/jobs/<identity>/progression.json` | Progress, quality counters and a local timestamp. |
| `local/jobs/<identity>/NNN-lang/NNN.json` | Batch IDs, source or intermediate text, translated values and retry/quality statistics. These files can contain the complete original text. |
| `local/jobs/<identity>/run.lock` | Local concurrency lock. |
| `local/jobs/rewrite.sqlite3` | Prompt hashes and rewritten values. Values can contain source-derived text. |
| `local/glossaries/`, `local/jobs/comedy/`, `local/results/BGT-*/variantes.json` | Project-specific names, route checkpoints, seeds, cached jury responses and source-indexed candidate scores and votes. Keep private. |
| `local/results/.en-cours-*/` | Incomplete temporary export. |
| `local/results/BGT-*/export/` | Replacement files and rebuilt archives; may include unchanged protected resources. |
| `local/results/BGT-*/traductions.json` | Source text as keys and final text as values. |
| `local/results/BGT-*/bilan.json` | Quality statistics and, for RomFS, selected paths. |
| `local/public/bad-game-translator-<fingerprint>.zip` | Deterministic source-only bundle created by `release.py --bundle`; review it before sharing. |

The BGT1 settings code contains none of these texts, paths, job identifiers or hardware details.

### 6. Security boundaries

- Input is manually selected and already readable. There are no game keys, decryption routines or downloads of game images.
- Paths reject traversal, absolute paths, device names, alternate data streams and unsafe archive entries. Links and junctions are refused. Extraction is bounded by file count, file size, total size and compression ratio.
- Original files are not edited. New outputs use exclusive creation and read-back checks. Archive rebuilding preserves unmodified members and verifies their pairing.
- Recognized tokens, identifiers, numbers and MSBT control records are preserved. Unsafe generated tokens and spreadsheet formulas fall back to the source.
- Runtime model loading is local, with `HF_HUB_OFFLINE=1`, telemetry disabled and `local_files_only=True`. No application telemetry or hidden network API is used.
- `release.py` allows only explicit public files and compares the index, working sources, blobs reachable from `main` and ZIP bytes. Other refs require separate review. It does not prove authorship, detect every secret, inspect commit messages or unreachable objects, verify remote settings or establish rights. Manual review remains required.

### 7. Setup and dependencies

1. `setup.ps1` creates a Python 3.12 environment if needed. The legacy `-Engine Demo` option is equivalent to `-Engine Auto -WithQwen`. It prepares M2M100 (about 1.94 GB) and Qwen3 (about 8 GB). `./setup.ps1 -Engine Demo -CheckOnly` verifies both models offline. Other engines include Qwen3 only with `-WithQwen`.
2. Full setup selects `Auto`, `CPU`, `CUDA`, `ROCm` or `Existing`, installs engine packages, then installs the common packages from `requirements.txt` with `--require-hashes` so the final shared versions match the lock. CPU, CUDA and ROCm artifacts are downloaded into `local/setup/` and verified against pinned SHA-256 values before installation. CPU/CUDA values come from the official PyTorch indexes, including the [PyTorch 2.9.1 cu128 wheel index](https://pytorch.org/get-started/previous-versions/#v291); ROCm values were computed from the official AMD artifacts on 26 December 2026.
3. The script reads `MODEL_REVISION` and `MODEL_FILES` from `bgt.py`, downloads missing M2M100 files from the pinned Hugging Face revision, verifies existing and new SHA-256 digests, checks `revision.txt` and calls `verify_model_files` before building the launcher.
4. `setup-rewrite.ps1` reads the Qwen3 manifest from `rewrite.py`, resumes partial downloads, verifies every file and calls `verify_model`.
5. To change common dependencies, edit `requirements.in`, regenerate and review `requirements.txt` with the command in [Contributing](CONTRIBUTING.md#english), then run the dry run with hash checks enabled. Review the licence and attribution requirements of each changed package, including separately pinned engine packages.

### 8. Tests and public-source release

Run from the source folder after full setup:

```powershell
./.venv/Scripts/python.exe -B -X utf8 -m unittest -q
./.venv/Scripts/python.exe -B -X utf8 release.py --bundle
```

The tests use fictional data and cover safe paths, archive limits, MSBT/SARC round trips, token preservation, CSV formula rejection, job identity, resume behavior, quality filters, rewrite cleaning, UI settings and release validation. The M2M100 manifest tests also cover modified files, extra files and wrong revisions.

`release.py` requires the staged snapshot to equal the reviewed working sources. It validates every file in `PUBLIC`, inspects the index and blobs reachable from `main`, and builds a sorted, deterministic ZIP under `local/public/`. Other branches, tags and refs are not inspected and must be reviewed separately before publication. Add every new public file to both `.gitignore` and `PUBLIC`; see [Contributing](CONTRIBUTING.md#english) for the review checklist and publication boundaries.

### 9. Limits and maintenance map

- Language detection, repetition detection and label guards are heuristics. They can miss errors or reject intentional text.
- The 96-token translation limit is independent of source length. Review capped and fallback rows in `bilan.json`.
- Text embedded in images, unsupported archive formats, nested archives and automatic dialogue pagination are out of scope. File checks cannot prove in-game layout or meaning.
- Rebuilt archives can copy unchanged assets and original passages. Review rights before sharing any output.
- Change format handling in `formats.py`, `msbt.py` or `sarc.py`; UI behavior in `app.py` and `ui_text.py`; translation and resume in `bgt.py`, `engine.py`, `jobs.py` and `quality.py`; rewriting in `rewrite.py`.
- Update both user guides and this document for behavior changes, both README files if the quick start is affected, the relevant legal documents for legal changes, and the allowlist for every new public file.

## Français

### 1. Objectif et limites

Bad Game Translator (BGT) est un assistant de bureau Windows local qui fait passer des textes par une ou plusieurs langues, permet de relire le résultat et écrit des fichiers de remplacement sans modifier les originaux. L’interface utilise Python et Tkinter. La traduction et la reformulation facultative fonctionnent localement avec M2M100 et Qwen3 ; seule la préparation télécharge des logiciels ou modèles.

BGT ne déchiffre pas les jeux, n’accepte pas leurs images, n’installe pas automatiquement les mods, ne pagine pas les dialogues et ne vérifie pas le rendu en jeu. Il traite uniquement des ressources lisibles sélectionnées manuellement. Les contenus de jeux et les mods produits peuvent rester protégés ; voir [Utilisation responsable](LEGAL.md#français).

### 2. Composants

| Fichier | Responsabilité |
| --- | --- |
| `Launcher.cs`, `build.ps1` | Compilent et lancent le lanceur Windows. Il trouve `.venv/Scripts/pythonw.exe` et `app.py`, démarre Python avec `-E -s -B -X utf8`, attend la fin et propose `--check`. |
| `app.py` | Assistant Tkinter en trois étapes (Source, Traduction, Aperçu et export), validation, langue, thread de calcul, file d’événements, pause/fermeture, presse-papiers et ouverture des résultats. |
| `ui_style.py` | Thème Tk, icônes, vues défilantes et suivi du focus clavier pour l’assistant et les fenêtres secondaires. |
| `ui_text.py` | Noms des langues, textes d’interface, diagnostics bilingues, messages de progression et préférence `local/interface.txt`. Les erreurs inconnues sont réduites à un type d’exception pour ne pas exposer de chemins ou textes arbitraires. |
| `demo.py` | Quatre exemples par langue d’interface, session Comédie en direct avec une nouvelle graine, historique des passages et sélection de Qwen3. |
| `presets.py` | Valide les codes BGT1 avec options Qwen3 et Comédie, sans les entrées du dictionnaire. |
| `comedy.py`, `glossary.py` | Calcul successif des parcours, contrôle des repères de noms et sélection parmi les résultats existants par Qwen3 avec cache local. Une consigne distincte peut générer des alias. |
| `hardware.py`, `panels.py`, `Install.cmd` | Détection hors ligne de la RAM et des périphériques PyTorch, fenêtres d’installation et de gestion des noms, assistant Windows facultatif. Installation en ligne séparée après fermeture de BGT. |
| `archives.py` | Parcours de dossiers sûr, contrôle des chemins/liens/noms réservés et lecture bornée des ZIP/Zstandard dans un dossier temporaire. |
| `romfs.py` | Trouve la racine et le périmètre RomFS, liste les candidats, propose des langues et valide la sélection exacte. |
| `formats.py` | Abstraction commune pour TXT, JSON, CSV, TSV, MSBT et MSBT en archive. Protège balises, champs réservés et cellules, transforme les textes et relit les exports. |
| `msbt.py` | Lit et écrit les sections MSBT UTF-16LE little-endian, dont LBL1 et TXT2. Préserve les contrôles binaires et vérifie que les autres sections restent inchangées. |
| `sarc.py` | Décodage/encodage Yaz0 borné et lecture de répertoires SARC 1.0. Reconstruit les archives en préservant autres membres, métadonnées, ordre et alignement, puis relit le résultat. |
| `bgt.py` | Orchestration : réglages, contrôles d’entrée, manifeste M2M100, routes, graines, identités de corpus/job, aperçu/export, textes courts et sortie finale. |
| `engine.py` | Configuration Hugging Face hors ligne, choix CPU/CUDA/ROCm, chargement local de M2M100, échantillonnage Chaos, contexte voisin et options de génération. |
| `jobs.py` | Tri des lots, points de sauvegarde par passage, écritures JSON atomiques, progression, pause, nouvelles tentatives et reprise compatible. |
| `quality.py` | Choix des exemples, détection des textes courts, voisins, boucles/troncatures, retries, validation des libellés, nombres/négations/actions opposées et variantes fixes. |
| `rewrite.py` | Manifeste et empreintes Qwen3, chargement hors ligne, prompts, nettoyage, génération déterministe, division des lots et cache SQLite. |
| `setup.ps1`, `setup-rewrite.ps1` | Installation en ligne des paquets et modèles, vérification des empreintes et compilation du lanceur. |
| `requirements.in`, `requirements.txt` | Dépendances communes directes et verrou Windows/Python 3.12 avec empreintes. Torch est résolu pour les dépendances partagées mais installé séparément par `setup.ps1` selon le moteur choisi. |
| `release.py` | Liste blanche publique, contrôles sources/index/historique et création du ZIP source déterministe. |
| `test_*.py` | Tests de régression fictifs pour formats, archives, calculs, qualité, reformulation, interface et publication. |

### 3. Traitement de bout en bout

#### 3.1 Démarrage et démo

1. Le lanceur démarre `app.py` depuis le dossier source. `App` lit `local/interface.txt`, détecte la présence des fichiers Qwen3 et initialise le formulaire.
2. **Lancer la démo** nécessite M2M100 et Qwen3. Les recommandations matérielles sont celles du mode **Comédie**. Si Qwen3 manque, BGT oriente l’utilisateur vers **Installation**. La session sélectionne quatre phrases indépendantes dans la langue de l’interface (français ou anglais) et tire une nouvelle graine.
3. En arrière-plan, la démo appelle `comedy.run` hors ligne en mode aperçu, sans dictionnaire de noms ni contexte. M2M100 enchaîne cinq parcours, un stable et quatre en mode Chaos. Chaque parcours compte cinq passages, dont le retour à la langue de départ. Qwen3 départage les résultats valides de chaque phrase sans les réécrire.
4. La file d’événements de l’interface transmet chaque passage dans l’ordre initial, avec les codes de langue retenus. On peut revoir chaque passage terminé de chaque parcours et la sélection finale. Le dossier temporaire contient les sauvegardes et la base du jury jusqu’à la fin du calcul, y compris en cas d’arrêt ou d’erreur. La démo fonctionne sans import ni export et préserve les réglages, les graines enregistrées et les calculs des projets.

#### 3.2 Import et validation

1. L’utilisateur sélectionne manuellement un fichier, dossier, archive ou racine RomFS extraite. Les images de jeux et sélections RomFS imbriquées sont refusées.
2. `archives.py` refuse liens, jonctions, fichiers spéciaux, chemins dangereux, noms réservés, entrées ZIP chiffrées et tailles ou taux de compression excessifs. ZIP et Zstandard sont lus dans un dossier temporaire privé.
3. `romfs.py` ou `formats.py` charge seulement les ressources prises en charge. Clés JSON dupliquées, colonnes CSV ambiguës, UTF-8 invalide et structures MSBT/SARC malformées sont refusées.
4. `formats.segment` sépare le texte traduisible des balises reconnues comme `{player}`, `%02d`, `$coin`, caractères de contrôle et icônes à usage privé. Les syntaxes de paramètres imbriquées sont opaques. Les formules de tableur ne sont pas traduites.
5. Les segments distincts sont collectés dans l’ordre de première occurrence. `quality.Neighbors` conserve jusqu’à deux textes voisins du même fichier pour les textes courts et `quality.examples` choisit jusqu’à trois phrases représentatives.

#### 3.3 Traduction et contrôle qualité

1. `bgt.execute` valide les réglages et choisit **inspect**, **preview** ou **export**. Un nouveau calcul Chaos reçoit une graine aléatoire ; Standard et le passage unique utilisent la graine de référence.
2. `bgt.route` construit la séquence linguistique. Avec au moins trois passages Chaos et une langue finale autre que l’anglais, l’anglais occupe l’avant-dernier passage. Le dernier cible toujours la langue demandée.
3. `bgt.model_run` vérifie chaque fichier M2M100 et la révision, charge tokenizer et modèle avec `local_files_only=True`, puis choisit le CPU ou le GPU compatible ayant le plus de mémoire en mode automatique.
4. `jobs.process` trie chaque passage par longueur, le divise en lots et dérive une graine de lot depuis la graine du projet, le passage et la position. La composition des lots peut donc changer les résultats.
5. `engine.py` exécute M2M100 avec une limite de 96 jetons. Standard utilise un décodage déterministe. Chaos échantillonne des jetons probables aux passages intermédiaires. Jusqu’à deux voisins peuvent influencer les états de l’encodeur au premier passage sans devenir une entrée du décodeur.
6. `quality.checked_batch` relance les lignes vides, répétitives ou tronquées avec des contraintes renforcées. Après tous les essais, la dernière valeur utilisable et sa langue sont conservées et comptées comme repli. Les libellés courts peuvent recevoir jusqu’à quatre candidats beam au dernier passage.
7. Les contrôles comparent les nombres et détectent certaines négations et actions opposées en français et anglais. Les variantes fixes et la reformulation Qwen3 peuvent encore changer la formulation ; ces contrôles ne prouvent pas le sens général.

Comédie conserve les lots d’origine de ses parcours principaux. Pour les noms sans alias ou une demande explicite de renouvellement, `comedy.name_plans` peut remplacer jusqu’à trois propositions courtes par des traductions Chaos en 8 passages dans la consigne de renommage. Ces parcours partagent la session M2M100, passent avant Qwen3 et ont leurs propres sauvegardes. Seuls les résultats arrivés dans la langue cible peuvent inspirer un nom. Ces parcours restent séparés de la sélection des dialogues et de l’historique de la démo. Le bilan les détaille dans `stats.name_routes` et indique le nombre de noms concernés dans `stats.extra_names`.

#### 3.4 Reformulation Qwen3 facultative

1. Si les fichiers de Qwen3 sont présents au démarrage, l’assistant présélectionne **Comédie** avec le jury Qwen3. Si on passe en Standard ou Chaos, **Reformulation locale** est le choix initial. Sans Qwen3, l’assistant démarre en **Chaos** avec **Garder le résultat** et ne télécharge rien.
2. Avant l’inférence, `rewrite.verify_model` vérifie chaque fichier épinglé, y compris la licence amont. Modèle et tokenizer chargent localement avec les drapeaux hors ligne Hugging Face et safetensors.
3. Les prompts de dialogue demandent une correction grammaticale qui préserve sens et formulations insolites. Les prompts de libellés demandent une variante concise qui préserve action, négation, direction et chiffres. Le prompt français des libellés courts demande aussi un style décalé et drôle, et certaines variantes fixes français/anglais sont humoristiques. Le texte généré n’est pas traité comme une instruction.
4. Les sorties sont normalisées puis refusées en cas de commentaire, séquence de contrôle, répétition, troncature, préfixe dangereux, libellé invalide ou génération sans fin de séquence. Une sortie refusée revient au brouillon.
5. La génération est déterministe, limitée à 128 nouveaux jetons et 1 024 jetons d’entrée par ligne de lot. Les grands lots sont divisés ; une erreur CUDA de mémoire provoque des divisions plus petites. Les corrections terminées sont mises en cache dans `local/jobs/rewrite.sqlite3` sous une empreinte de la révision, limite, cible et prompt.

#### 3.5 Export et relecture

1. Avant l’export, l’interface avertit que la sortie peut contenir des textes originaux et protégés et demande de confirmer les droits.
2. `check_generated` restaure la source pour les valeurs vides, balises inventées ou formules de tableur. En réutilisation JSON, le dictionnaire doit couvrir exactement les segments source.
3. Les fichiers sont écrits dans un nouveau dossier temporaire `local/results/.en-cours-*`. Le mode RomFS conserve les chemins sous `export/Bad Game Translator/romfs/` ; le mode fichier utilise `export/patch/`.
4. Les MSBT produits sont décodés et comparés. Les sorties SARC/Yaz0 sont décompressées et comparées membre par membre. Les autres ressources sont préservées et peuvent donc aussi être copiées dans le mod.
5. `traductions.json` et `bilan.json` enregistrent le dictionnaire et les statistiques. Après une écriture réussie, le dossier temporaire devient `local/results/BGT-*`. BGT n’installe jamais le résultat dans un jeu.

### 4. Reprise et déterminisme

- `corpus_id` hache les textes source ordonnés. L’identité du calcul couvre aussi réglages, graine, empreinte du modèle, route, taille de lot, indicateur d’aperçu, métadonnées matériel/logiciel et empreinte du contexte.
- Chaque lot terminé est enregistré en JSON dans un dossier de passage. `progression.json` conserve le préfixe terminé et les compteurs. `run.lock` empêche l’usage simultané du même calcul.
- Les points de sauvegarde JSON sont écrits dans un fichier temporaire puis remplacés atomiquement, avec nouvelles tentatives en cas d’erreur de permission transitoire.
- La pause agit après le lot courant. La reprise exige les mêmes textes ordonnés et des réglages compatibles, notamment graine et taille de lot. Les aperçus sont séparés et ne sont jamais réutilisés comme calculs complets. Un calcul complet compatible peut hériter d’un préfixe ancien sans le modifier.
- Chaos contrôle la route et les tirages ; taille de lot, matériel, versions des bibliothèques et ordre d’entrée peuvent changer le résultat. La génération finale normale et Qwen3 sont déterministes.
- La réutilisation de `traductions.json` exige une correspondance exacte des clés. Désactivez la reformulation pour réutiliser à l’identique le texte traduit sauvegardé ; la mise en forme des fichiers peut encore changer.

### 5. Carte des données locales

Tout le contenu de `local/` est ignoré par Git et doit être traité comme privé, sauf le ZIP source explicitement relu dans `local/public/`.

| Chemin | Contenu et impact de confidentialité |
| --- | --- |
| `local/interface.txt` | Langue de l’interface, `fr` ou `en`. |
| `local/chaos-seed.json` | Dernière graine Chaos utilisée pour un nouveau calcul. |
| `local/model/` | Sept fichiers M2M100 épinglés et `revision.txt`. Vérifiés pendant la préparation et avant chaque calcul. |
| `local/rewrite-model/` | Neuf fichiers Qwen3 épinglés, dont `LICENSE`. Les noms et fichiers non vides sont contrôlés au démarrage ; toutes les empreintes sont vérifiées avant l’inférence. |
| `local/setup/` | Artefacts des moteurs CPU, CUDA ou ROCm mis en cache. Chaque fichier existant est vérifié par SHA-256 avant réutilisation ou installation ; ignoré par Git et exclu des paquets de sources. L’ensemble ROCm nécessite environ 2,19 Go. |
| `local/jobs/<identity>/manifest.json` | Réglages, graine, empreinte du modèle, route, version de Torch, nom du GPU, taille de lot et empreintes du corpus/contexte. |
| `local/jobs/<identity>/progression.json` | Progression, compteurs qualité et horodatage local. |
| `local/jobs/<identity>/NNN-lang/NNN.json` | Identifiants de lot, texte source ou intermédiaire, traductions et statistiques. Ces fichiers peuvent contenir tout le texte original. |
| `local/jobs/<identity>/run.lock` | Verrou local de concurrence. |
| `local/jobs/rewrite.sqlite3` | Empreintes de prompts et valeurs réécrites, potentiellement dérivées du texte source. |
| `local/glossaries/`, `local/jobs/comedy/`, `local/results/BGT-*/variantes.json` | Noms par projet, lots, graines, réponses du jury et propositions avec notes et votes indexés par le texte original. À garder privés. |
| `local/results/.en-cours-*/` | Export temporaire incomplet. |
| `local/results/BGT-*/export/` | Fichiers de remplacement et archives reconstruites, pouvant inclure des ressources protégées inchangées. |
| `local/results/BGT-*/traductions.json` | Texte source comme clés et texte final comme valeurs. |
| `local/results/BGT-*/bilan.json` | Statistiques qualité et, en RomFS, chemins sélectionnés. |
| `local/public/bad-game-translator-<fingerprint>.zip` | Bundle source déterministe créé par `release.py --bundle` ; à relire avant partage. |

Le code BGT1 ne contient aucun de ces textes, chemins, identifiants de calcul ou détails matériels.

### 6. Frontières de sécurité

- L’entrée est sélectionnée manuellement et déjà lisible. Il n’existe ni clés de jeu, ni déchiffrement, ni téléchargement d’images de jeux.
- Les chemins refusent la traversée de répertoires, les chemins absolus, les noms de périphériques, les flux de données alternatifs et les entrées d’archive dangereuses. Liens et jonctions sont refusés. L’extraction est bornée par nombre, taille, total et taux de compression.
- Les originaux ne sont pas modifiés. Les sorties utilisent une création exclusive et des contrôles de relecture. La reconstruction préserve les membres inchangés et vérifie leur association.
- Balises reconnues, identifiants, nombres et contrôles MSBT sont préservés. Les balises générées dangereuses et formules de tableur reviennent à la source.
- Les modèles chargent localement avec `HF_HUB_OFFLINE=1`, télémétrie désactivée et `local_files_only=True`. Aucune télémétrie applicative ou API réseau cachée n’est utilisée.
- `release.py` n’autorise que des fichiers publics explicites et compare index, sources, blobs accessibles depuis `main` et octets du ZIP. Les autres refs exigent une revue séparée. Il ne prouve ni la paternité ni l’absence de tout secret. Il n’inspecte ni les messages de commit ni les objets inatteignables, ne vérifie pas les réglages distants et n’établit pas les droits. La revue manuelle reste nécessaire.

### 7. Préparation et dépendances

1. `setup.ps1` crée si nécessaire un environnement Python 3.12. L’ancienne option `-Engine Demo` équivaut à `-Engine Auto -WithQwen`. Elle prépare M2M100 (environ 1,94 Go) et Qwen3 (environ 8 Go). La commande `./setup.ps1 -Engine Demo -CheckOnly` vérifie les deux modèles hors ligne. Les autres moteurs incluent Qwen3 uniquement avec `-WithQwen`.
2. La préparation complète choisit `Auto`, `CPU`, `CUDA`, `ROCm` ou `Existing`, installe les paquets du moteur, puis installe les paquets communs depuis `requirements.txt` avec `--require-hashes` afin que les versions partagées finales correspondent au verrou. Les artefacts CPU, CUDA et ROCm sont téléchargés dans `local/setup/` et vérifiés contre des valeurs SHA-256 épinglées avant installation. Les valeurs CPU/CUDA proviennent des index officiels PyTorch, dont [l’index cu128 de PyTorch 2.9.1](https://pytorch.org/get-started/previous-versions/#v291) ; les valeurs ROCm ont été calculées depuis les artefacts AMD officiels le 26 décembre 2026.
3. Le script lit `MODEL_REVISION` et `MODEL_FILES` dans `bgt.py`, télécharge les fichiers M2M100 manquants depuis la révision Hugging Face épinglée, vérifie les SHA-256 existants et nouveaux, contrôle `revision.txt` et appelle `verify_model_files` avant de compiler le lanceur.
4. `setup-rewrite.ps1` lit le manifeste Qwen3 dans `rewrite.py`, reprend les téléchargements partiels, vérifie chaque fichier et appelle `verify_model`.
5. Pour changer les dépendances communes, modifiez `requirements.in`, régénérez et relisez `requirements.txt` avec la commande de [Contribuer](CONTRIBUTING.md#français), puis simulez l’installation avec vérification des empreintes. Vérifiez la licence et les obligations d’attribution de chaque paquet modifié, y compris les paquets du moteur épinglés séparément.

### 8. Tests et publication des sources

Depuis le dossier source, après la préparation complète :

```powershell
./.venv/Scripts/python.exe -B -X utf8 -m unittest -q
./.venv/Scripts/python.exe -B -X utf8 release.py --bundle
```

Les tests utilisent des données fictives et couvrent les chemins sûrs, les limites d’archives, les allers-retours MSBT/SARC, la préservation des balises, le refus des formules CSV, l’identité et la reprise des calculs, les filtres qualité, le nettoyage de reformulation, les réglages d’interface et la validation de publication. Les tests du manifeste M2M100 couvrent aussi les fichiers modifiés, les fichiers supplémentaires et les révisions incorrectes.

`release.py` exige que l’instantané indexé soit identique aux sources relues. Il valide chaque fichier de `PUBLIC`, inspecte l’index et les blobs accessibles depuis `main`, et construit un ZIP trié et déterministe dans `local/public/`. Les autres branches, étiquettes et refs ne sont pas inspectés et doivent être relus séparément avant publication. Ajoutez chaque nouveau fichier public à `.gitignore` et à `PUBLIC` ; voir [Contribuer](CONTRIBUTING.md#français) pour la liste de contrôle et les limites de publication.

### 9. Limites et guide de maintenance

- La détection de langue, des répétitions et les gardes de libellés sont des heuristiques. Elles peuvent manquer des erreurs ou refuser un texte volontaire.
- La limite de 96 jetons de traduction est indépendante de la longueur source. Relisez les lignes plafonnées et les replis dans `bilan.json`.
- Le texte dans les images, formats d’archive non pris en charge, archives imbriquées et pagination automatique sont hors périmètre. Les contrôles de fichiers ne prouvent ni mise en page en jeu ni signification.
- Les archives reconstruites peuvent copier des ressources et passages originaux inchangés. Vérifiez les droits avant tout partage.
- Modifiez les formats dans `formats.py`, `msbt.py` ou `sarc.py` ; l’interface dans `app.py` et `ui_text.py` ; traduction et reprise dans `bgt.py`, `engine.py`, `jobs.py` et `quality.py` ; la reformulation dans `rewrite.py`.
- Mettez à jour les deux guides d’utilisation et ce document pour les changements de comportement, les deux README si le démarrage rapide est concerné, les documents juridiques concernés si les conditions changent et la liste blanche pour chaque nouveau fichier public.
