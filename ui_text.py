"""Names and localized diagnostics for the desktop wizard."""
import json
from pathlib import Path
import zipfile


SOURCE_TYPES = {
    "folder": (
        ("Dossier RomFS", "RomFS folder"),
        ("Crée un mod à partir d’un dossier romfs déjà extrait. Tu pourras choisir les fichiers d’une seule langue.",
         "Build a mod from an extracted romfs folder. You can pick the files for a single language."),
        ("Les images de jeu ne sont pas acceptées.", "Game images are unsupported."),
    ),
    "files": (
        ("Fichiers et archives", "Files and archives"),
        ("Traduis un fichier, une archive ou un dossier de textes. Choisis ensuite le format de sortie.",
         "Translate a file, an archive or a folder of text. Pick an output format in the next step."),
        ("ZIP et Zstandard acceptés.", "ZIP and Zstandard supported."),
    ),
}

# Each mode has a short comparison visible before selection and a more detailed explanation.
MODES = {
    "standard": (
        ("Standard", "Standard"), ("Parcours fixe", "Fixed route"),
        ("Pour comparer plusieurs essais", "For repeatable comparisons"),
        ("M2M100 suit les mêmes langues et privilégie les mots les plus probables. "
         "Le sens peut évoluer au fil des passages.",
         "M2M100 follows a fixed language route and favors likely words. Meaning can drift with each pass."),
    ),
    "chaos": (
        ("Chaos", "Chaos"), ("Aléatoire", "Random route"),
        ("Pour des tournures inattendues", "For unexpected wording"),
        ("M2M100 fait varier les langues et les mots intermédiaires. Change la graine dans les options avancées "
         "pour une autre version. Durée proche de Standard.",
         "M2M100 varies the languages and wording between passes. Change the seed in Advanced settings "
         "for a new version. Takes about as long as Standard."),
    ),
    "comedy": (
        ("Comédie", "Comedy"), ("Jury Qwen3", "Qwen3 judge"),
        ("Pour privilégier l’humour et la clarté", "For humor and clarity"),
        ("M2M100 traduit en deux passages ou plus. Qwen3 choisit une réplique existante sans la réécrire. "
         "Plus de parcours donnent plus de choix au jury et allongent le calcul.",
         "M2M100 translates in two or more passes. Qwen3 selects an existing line without rewriting it. "
         "More routes give the judge more choices and take longer."),
    ),
}

TASKS = {
    "discover": ("Recherche des fichiers", "Finding files"),
    "inspect": ("Vérification de la source", "Checking the source"),
    "preview": ("Préparation de l’aperçu", "Preparing a preview"),
    "export": ("Création de l’export", "Creating the export"),
    "name": ("Recherche d’un autre nom", "Looking for another name"),
    "demo": ("Traduction en direct", "Live translation"),
}

NAMES = {
    code: (fr, en) for code, fr, en in (row.split("|") for row in """af|Afrikaans|Afrikaans
am|Amharique|Amharic
ar|Arabe|Arabic
ast|Asturien|Asturian
az|Azéri|Azerbaijani
ba|Bachkir|Bashkir
be|Biélorusse|Belarusian
bg|Bulgare|Bulgarian
bn|Bengali|Bengali
br|Breton|Breton
bs|Bosnien|Bosnian
ca|Catalan|Catalan
ceb|Cebuano|Cebuano
cs|Tchèque|Czech
cy|Gallois|Welsh
da|Danois|Danish
de|Allemand|German
el|Grec|Greek
en|Anglais|English
es|Espagnol|Spanish
et|Estonien|Estonian
fa|Persan|Persian
ff|Peul|Fula
fi|Finnois|Finnish
fr|Français|French
fy|Frison|Frisian
ga|Irlandais|Irish
gd|Gaélique écossais|Scottish Gaelic
gl|Galicien|Galician
gu|Gujarati|Gujarati
ha|Haoussa|Hausa
he|Hébreu|Hebrew
hi|Hindi|Hindi
hr|Croate|Croatian
ht|Créole haïtien|Haitian Creole
hu|Hongrois|Hungarian
hy|Arménien|Armenian
id|Indonésien|Indonesian
ig|Igbo|Igbo
ilo|Ilocano|Ilocano
is|Islandais|Icelandic
it|Italien|Italian
ja|Japonais|Japanese
jv|Javanais|Javanese
ka|Géorgien|Georgian
kk|Kazakh|Kazakh
km|Khmer|Khmer
kn|Kannada|Kannada
ko|Coréen|Korean
lb|Luxembourgeois|Luxembourgish
lg|Ganda|Ganda
ln|Lingala|Lingala
lo|Lao|Lao
lt|Lituanien|Lithuanian
lv|Letton|Latvian
mg|Malgache|Malagasy
mk|Macédonien|Macedonian
ml|Malayalam|Malayalam
mn|Mongol|Mongolian
mr|Marathi|Marathi
ms|Malais|Malay
my|Birman|Burmese
ne|Népalais|Nepali
nl|Néerlandais|Dutch
no|Norvégien|Norwegian
ns|Sotho du Nord|Northern Sotho
oc|Occitan|Occitan
or|Odia|Odia
pa|Pendjabi|Punjabi
pl|Polonais|Polish
ps|Pachto|Pashto
pt|Portugais|Portuguese
ro|Roumain|Romanian
ru|Russe|Russian
sd|Sindhi|Sindhi
si|Cingalais|Sinhala
sk|Slovaque|Slovak
sl|Slovène|Slovenian
so|Somali|Somali
sq|Albanais|Albanian
sr|Serbe|Serbian
ss|Swati|Swati
su|Soundanais|Sundanese
sv|Suédois|Swedish
sw|Swahili|Swahili
ta|Tamoul|Tamil
th|Thaï|Thai
tl|Tagalog|Tagalog
tn|Tswana|Tswana
tr|Turc|Turkish
uk|Ukrainien|Ukrainian
ur|Ourdou|Urdu
uz|Ouzbek|Uzbek
vi|Vietnamien|Vietnamese
wo|Wolof|Wolof
xh|Xhosa|Xhosa
yi|Yiddish|Yiddish
yo|Yoruba|Yoruba
zh|Chinois|Chinese
zu|Zoulou|Zulu""".splitlines())
}


def preference(base):
    try:
        lang = (base/"interface.txt").read_text("ascii").strip()
        return lang if lang in ("fr", "en") else "fr"
    except (OSError, UnicodeError):
        return "fr"


def remember(base, lang):
    base.mkdir(exist_ok=True, parents=True)
    file = base/"interface.txt"
    if file.is_symlink():
        raise OSError("interface.txt")
    file.write_text(lang, encoding="ascii")


def progress_detail(lang, task, message):
    """Split existing worker notifications without assuming a particular device name."""
    def t(fr, en):
        return en if lang == "en" else fr

    if not message:
        if task == "discover":
            return t("Lecture du dossier RomFS…", "Reading the RomFS folder…"), ""
        if task == "name":
            return t("Préparation du dictionnaire…", "Preparing the dictionary…"), ""
        return t("Lecture des fichiers…", "Reading files…"), ""
    if message.startswith("Comédie · Qwen3"):
        parts = message.split(" · ")
        stage = {"1/3": t("Notation", "Scoring"), "2/3": t("Seconde lecture", "Second reading"),
                 "3/3": t("Vote final", "Final vote")}
        if len(parts) == 4 and parts[2] in stage:
            return ("Qwen3   ·   " + stage[parts[2]],
                    t("Étape ", "Stage ") + parts[2] + "   ·   " + parts[3])
        return t("Jury Comédie", "Comedy judge") + "   ·   Qwen3", ""
    if message.startswith("Reformulation · "):
        return t("Reformulation", "Rewriting") + "   ·   Qwen3", message.rsplit(" · ", 1)[-1]
    phase = t("Traduction", "Translation")
    if message.startswith("Comédie · "):
        index, _, message = message.removeprefix("Comédie · ").partition(" · ")
        if index.startswith("Noms "):
            phase = t("Noms récurrents · ", "Recurring names · ") + index.removeprefix("Noms ")
        else:
            phase = t("Parcours ", "Route ") + index
    elif "Boucles " not in message:
        return progress_text(lang, message), ""
    # A model progress event carries the device, pass/languages, total work and quality counters.
    message = progress_text(lang, message)
    parts = message.rsplit("   ·   ", 3)
    if len(parts) == 4:
        device, current, total, checks = parts
        message = t("Passage ", "Pass ") + current + "   ·   " + total + "   ·   " + device + "\n" + checks
    return phase + "   ·   M2M100", message


def progress_text(lang, message):
    if lang == "fr":
        return message
    if message.startswith("Comédie ·"):
        message = (message.replace("Comédie ·", "Comedy ·")
                   .replace("Vérification du modèle local…", "Checking the local model…")
                   .replace("Chargement sur ", "Loading model on "))
    if "Boucles " in message:
        return (message.replace("Boucles ", "Loops ").replace("Réessais ", "Retries ")
                .replace("Replis ", "Fallbacks "))
    if message.startswith("Reformulation · "):
        return message.replace("Reformulation", "Rewriting", 1)
    if message.startswith("Chargement sur "):
        return "Loading model on " + message.removeprefix("Chargement sur ")
    return {"Lecture et contrôle des fichiers…": "Checking source files…",
            "Chargement de Qwen3…": "Loading Qwen3…",
            "Vérification du modèle local…": "Checking the local model…",
            "Écriture et relecture…": "Writing and verifying output…"}.get(message, message)


# Present actionable messages for errors from parsers, the model and the OS.
def diagnostic(exc):
    msg = str(exc)
    if isinstance(exc, json.JSONDecodeError):
        return (f"JSON invalide à la ligne {exc.lineno}, colonne {exc.colno}.",
                f"Invalid JSON at line {exc.lineno}, column {exc.colno}.")
    if isinstance(exc, FileNotFoundError):
        name = Path(exc.filename).name if exc.filename else ""
        if name == "pytorch_model.bin":
            return ("Modèle absent. Exécute setup.ps1 ou utilise un export JSON.",
                    "Model missing. Run setup.ps1 or use a saved JSON translation.")
        return (f"Fichier introuvable — {name}", f"File not found — {name}")
    if isinstance(exc, PermissionError):
        return ("Accès refusé. Vérifie les droits ou si un autre calcul utilise ces fichiers.",
                "Access denied. Check permissions or whether another job is using these files.")
    if isinstance(exc, (zipfile.BadZipFile, zipfile.LargeZipFile)):
        return ("Archive ZIP illisible ou trop grande.", "Unreadable or oversized ZIP file.")
    if isinstance(exc, UnicodeError):
        return ("Encodage illisible. Les textes génériques doivent être en UTF-8.",
                "Unreadable encoding. Generic text files must use UTF-8.")
    if "out of memory" in msg.lower() or isinstance(exc, MemoryError):
        return ("Mémoire insuffisante. Réduis la taille du lot dans les options avancées.",
                "Out of memory. Reduce the batch size in Advanced settings.")
    if msg.startswith("Colonne absente"):
        return (msg, "Missing or duplicate column — " + msg.split("—")[-1].strip())
    if msg.startswith("Ressource RomFS incompatible"):
        name = msg.partition("— ")[2]
        return (f"Vérifie le format, la clé ou la colonne, ou retire ce fichier — {name}",
                f"Check the format, key or column, or deselect this file — {name}")
    if msg.startswith("Aucun fichier "):
        return (msg, f"No compatible {msg.split()[2]} files found. Check the format.")
    if isinstance(exc, (ValueError, RuntimeError)):
        for starts, hint in ERRORS:
            if msg.startswith(starts):
                return msg, hint
    if isinstance(exc, ModuleNotFoundError):
        return ("Dépendances manquantes. Lance ./setup.ps1 puis redémarre BGT.",
                "Missing dependencies. Run ./setup.ps1 and restart BGT.")
    if msg.startswith(("Fichiers M2M100", "Fichier M2M100", "Révision M2M100")):
        return ("Modèle M2M100 absent ou invalide. Vérifie local/model puis lance ./setup.ps1.",
                "Missing or invalid M2M100 model. Check local/model and run ./setup.ps1.")
    # Keep a diagnostic identifier without exposing private paths or arbitrary text.
    return (f"Échec du traitement ({type(exc).__name__}). Vérifie les fichiers et les réglages.",
            f"Processing failed ({type(exc).__name__}). Check the files and settings.")


ERRORS = [
    (("Dictionnaire de noms",), "Check the names and aliases. Use a different alias for each name."),
    (("Comédie exige",), "Comedy needs at least two passes and a valid profile."),
    (("Modèle de reformulation",), "Check local/rewrite-model and run setup-rewrite.ps1."),
    (("Aucun texte RomFS",), "No recognized RomFS text. Choose TXT, JSON, CSV, TSV or MSBT files, "
     "or supported SZS/SARC archives containing MSBT files."),
    (("SARC", "Yaz0"), "Unsupported, damaged or oversized archive. Choose a readable SARC or Yaz0 with MSBT messages."),
    (("Limite d’analyse des archives",), "Archive scan limit reached. Choose a language subfolder."),
    (("Dossier RomFS attendu",), "Choose an extracted RomFS folder."),
    (("Dossier RomFS imbriqué",), "Nested RomFS detected. Select the romfs folder of a single game."),
    (("Sélection RomFS",), "Select the RomFS folder again and check your file selection."),
    (("Trop de fichiers RomFS",), "Too many text files. Choose a language subfolder inside romfs."),
    (("Le mode *",), "Use * only for a flat JSON dictionary of text values."),
    (("Champ", "Clé JSON", "Indique un champ", "Aucun texte", "Colonnes"),
     "Check the text field, column header, duplicate keys and input size."),
    (("Sélectionne un dossier",), "Choose a separate input folder outside the app workspace."),
    (("Langues du modèle", "Poids M2M100"), "Model files do not match. Check setup.ps1."),
    (("GPU", "invalid device", "CUDA", "HIP"), "GPU unavailable. Choose CPU in Advanced settings."),
    (("Texte trop long",), "Split long source lines to fit the model."),
    (("Résultats déjà",), "These results already exist. Choose Use saved translations."),
    (("Liste de messages", "Doublon", "Les fichiers", "Export JSON", "L'export", "Export incompatible"),
     "Choose a valid JSON export that matches this source and game language exactly."),
    (("Source absente", "Nom réservé", "Format non pris", "Fichier spécial", "Lien MSBT"),
     "Choose a supported local source. Links and reserved names are blocked."),
    (("Chemin", "Taille", "Entrée ZIP", "ZIP", "Trop d'entrées", "Limite", "Dossier trop", "Sortie hors",
      "Fichier .zst", "Flux Zstandard"), "Unsafe path, unsupported archive or size limit exceeded."),
    (("Texte vide", "Jeton", "Début de cellule", "Caractère réservé"),
     "Check the translation for missing text, unsafe formulas or changed placeholders."),
    (("Sauvegarde", "Lot incompatible"), "The saved job is incompatible. Check the input and settings."),
    (("Fichier binaire",), "Expected UTF-8 text. Check the file format and encoding."),
    (("Contrôle", "Échec du contrôle", "Dépassement", "Commande", "Perte", "Nombre de messages", "Sections"),
     "Output verification failed. Check text size, formatting and control codes."),
    (("Table", "En-tête", "Message", "Section", "Alignement", "Position", "Décodage"),
     "Unsupported or incomplete message data. Verify the source files."),
]
