"""Bad Game Translator — exécution locale, reprise et sorties privées."""
from contextlib import contextmanager
import csv
from dataclasses import dataclass, replace
from hashlib import sha256, file_digest
import json
import os
from pathlib import Path
import random
import secrets
import struct
from tempfile import mkdtemp

from archives import eligible, linked, source
from formats import FORMATS, GENERIC, check_generated, load_documents
from quality import Neighbors, action_variant, examples, label_candidate, short_text, similar_label
from romfs import RESOURCES, ROMFS_FOLDER, candidates, load_selection
from jobs import process, read, write

LOCAL = Path(__file__).resolve().parent/"local"
LANGUAGES = """af am ar ast az ba be bg bn br bs ca ceb cs cy da de el en es et fa
ff fi fr fy ga gd gl gu ha he hi hr ht hu hy id ig ilo is it ja jv ka kk km kn ko lb
lg ln lo lt lv mg mk ml mn mr ms my ne nl no ns oc or pa pl ps pt ro ru sd si sk
sl so sq sr ss su sv sw ta th tl tn tr uk ur uz vi wo xh yi yo zh zu""".split()
MODEL_REVISION = "55c2e61bbf05dfb8d7abccdc3fae6fc8512fd636"
MODEL_FILES = {
    "config.json": "df0ae43e4e4b0d7e3c97b7f447857a70ef6b6a2aa1f145cedbcc730d95f67134",
    "generation_config.json": "aed76366507333ddbb8bd49960f23c82fe6446b3319a46a54befdb45324ccf61",
    "sentencepiece.bpe.model": "d8f7c76ed2a5e0822be39f0a4f95a55eb19c78f4593ce609e2edbc2aea4d380a",
    "special_tokens_map.json": "c1a4f86c3874d279ae1b2a05162858db5dd6c61665d84223ed886cbcff08fda6",
    "tokenizer_config.json": "a53e6aa83da0b82565ed90c3849056307a9453843322ac5b8439ec4b9497fe48",
    "vocab.json": "b6e77e474aeea8f441363aca7614317c06381f3eacfe10fb9856d5081d1074cc",
    "pytorch_model.bin": "d907ea45e4e4b9db163382a6674f6218b3c59566fe06d77f4055c208b4e87ed1",
}
MODEL_SHA = MODEL_FILES["pytorch_model.bin"]
ROMFS = "Mod RomFS"
PATCH = "Fichiers séparés"
REFERENCE_SEED = 42
SEED_LIMIT = 2**32


@dataclass(frozen=True)
class Settings:
    path: Path
    game: str = GENERIC
    fmt: str = "TXT"
    field: str = "text"
    src: str = "fr"
    dst: str = "fr"
    steps: int = 5
    mode: str = "chaos"
    device: str = "auto"
    batch: int = 24
    output: str = PATCH
    reuse: Path | None = None
    seed: int | None = None
    selection: tuple[str, ...] = ()
    column: str = "text"
    rewrite: bool = False
    candidates: int = 5
    memory: str = "auto"
    context: bool = True
    # Humour, readability, resemblance, novelty, variety (0..5).
    weights: tuple[int, ...] = (5, 5, 1, 4, 4)


def new_seed(previous=None):
    """Tirage indépendant du nom, du matériel et du compte de l'utilisateur."""
    while True:
        value = secrets.randbelow(SEED_LIMIT)
        if value not in (previous, REFERENCE_SEED):
            return value


def valid_seed(value):
    return type(value) is int and 0 <= value < SEED_LIMIT


def check_download(filename, digest):
    """Verify a partial download before publishing it under the model filename."""
    path = Path(filename)
    if linked(path) or not path.is_file():
        raise ValueError("Invalid model download")
    with path.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError("Invalid model digest")


def verify_model_files(model):
    """Refuse missing, extra, modified or wrong-revision M2M100 files."""
    model = Path(model)
    expected = set(MODEL_FILES) | {"revision.txt"}
    if linked(model) or not model.is_dir() or {p.name for p in model.iterdir()} != expected:
        raise ValueError("Fichiers M2M100 absents ou inattendus. Vérifiez local/model.")
    revision = model/"revision.txt"
    if (linked(revision) or not revision.is_file()
            or revision.read_text("ascii").strip() != MODEL_REVISION):
        raise ValueError("Révision M2M100 inattendue. Vérifiez local/model.")
    for name, digest in MODEL_FILES.items():
        path = model/name
        if linked(path) or not path.is_file():
            raise ValueError(f"Fichier M2M100 absent ou invalide : {name}")
        with path.open("rb") as f:
            if file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError(f"Fichier M2M100 inattendu : {name}")


def last_seed(base=LOCAL):
    try:
        value = read(base/"chaos-seed.json")
        if valid_seed(value):
            return value
    except (OSError, ValueError):
        pass
    return new_seed()


def corpus_id(texts):
    return sha256(json.dumps(texts, ensure_ascii=False).encode()).hexdigest()


def saved_seed(jobs, corpus):
    """Pick the latest full Chaos run for these texts, including older jobs."""
    if not jobs.is_dir() or linked(jobs):
        return None
    latest, seed = -1, None
    remembered = jobs/"comedy"/(corpus+".json")
    if not linked(remembered.parent) and not linked(remembered) and remembered.is_file():
        try:
            if remembered.stat().st_size <= 16 and valid_seed(value := read(remembered)):
                latest, seed = remembered.stat().st_mtime_ns, value
        except (OSError, ValueError):
            pass
    for folder in jobs.iterdir():
        if len(folder.name) != 64 or linked(folder):
            continue
        path = folder/"manifest.json"
        progress = folder/"progression.json"
        try:
            if linked(path) or not path.is_file() or path.stat().st_size > 65536:
                continue
            info = read(path)
            if (not isinstance(info, dict) or info.get("corpus") != corpus
                    or info.get("preview") is not False or info.get("mode") != "chaos"
                    or not isinstance(info.get("languages"), list) or len(info["languages"]) < 2):
                continue
            value = info.get("seed", REFERENCE_SEED if info.get("version") == 1 else None)
            checkpoint = progress if not linked(progress) and progress.is_file() else path
            modified = checkpoint.stat().st_mtime_ns
            if valid_seed(value) and modified > latest:
                latest, seed = modified, value
        except (OSError, ValueError):
            continue
    return seed


def route(src, dst, steps, mode, seed=REFERENCE_SEED):
    if (src not in LANGUAGES or dst not in LANGUAGES or not 1 <= steps <= 100
            or mode not in ("chaos", "standard") or not valid_seed(seed)):
        raise ValueError("Langues, mode ou nombre de passages invalide")
    pool = [lang for lang in LANGUAGES if lang != dst]
    random.Random(seed if mode == "chaos" else REFERENCE_SEED).shuffle(pool)
    if mode == "chaos" and dst != "en" and steps >= 3:
        pool.remove("en")
        pool.insert(steps-2, "en")
    if steps > 1 and pool[0] == src:
        pool[0], pool[-1] = pool[-1], pool[0]
    return pool[:steps-1]+[dst]


@contextmanager
def lock_job(folder):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder/"run.lock").open("a+b") as lock:
        lock.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def job_identity(jobs, metadata, seed):
    manifest = dict(metadata, version=2, seed=seed)
    return jobs/sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest(), manifest


@contextmanager
def quality_job(jobs, metadata, seed, contexts):
    digest = sha256(json.dumps(contexts, ensure_ascii=False).encode()).hexdigest()
    new_metadata = dict(metadata, quality_version=1, context_hash=digest)
    job, manifest = job_identity(jobs, new_metadata, seed)
    with lock_job(job):
        path = job/"manifest.json"
        if path.exists():
            saved = read(path)
            inherited = saved.pop("inherited", 0)
            if saved != manifest:
                raise ValueError("Sauvegarde incompatible")
        else:
            inherited = 0

        # Never reuse an old preview. For a full run, pin the completed prefix
        # of a matching older job and leave all of its files untouched.
        legacy, old_manifest = job_identity(jobs, metadata, seed)
        if not metadata["preview"] and (inherited or (
                not path.exists() and (legacy/"progression.json").is_file())):
            with lock_job(legacy):
                if read(legacy/"manifest.json") != old_manifest:
                    raise ValueError("Sauvegarde incompatible")
                if not path.exists():
                    inherited = read(legacy/"progression.json")["dernier_point"]
                if not 0 <= inherited <= metadata["count"] * len(metadata["languages"]):
                    raise ValueError("Sauvegarde incompatible")
                if not path.exists():
                    write(path, dict(manifest, inherited=inherited))
                yield job, legacy, inherited
        else:
            if not path.exists():
                write(path, manifest)
            yield job, None, 0


def model_run(settings, texts, jobs, notify, paused, preview, contexts=None, *, on_pass=None,
              session=None, languages=None, beams=1, name_mask=None):
    from engine import torch, M2M100Tokenizer, make_translator, select_device
    if session is None:
        session = {}
    if "runtime" not in session:
        notify(0, "Vérification du modèle local…")
        model = LOCAL/"model"
        verify_model_files(model)
        tokenizer = M2M100Tokenizer.from_pretrained(model, local_files_only=True, src_lang=settings.src)
        if set(tokenizer.lang_code_to_id) != set(LANGUAGES):
            raise ValueError("Langues du modèle incompatibles")
        session["runtime"] = tokenizer, *select_device(settings.device)
    tokenizer, device, card = session["runtime"]
    langs = languages or route(settings.src, settings.dst, settings.steps, settings.mode, settings.seed)
    metadata = dict(model=MODEL_SHA, mode=settings.mode, languages=langs,
                    torch=str(torch.__version__), device=card, src=settings.src,
                    batch=settings.batch, preview=preview, count=len(texts),
                    corpus=corpus_id(texts))
    if beams != 1:
        metadata["beams"] = beams
    if name_mask:
        metadata["name_guard"] = corpus_id(list(name_mask.decode))
    if contexts is None:
        contexts = [""] * len(texts)
    with quality_job(jobs, metadata, settings.seed, contexts) as (job, legacy, inherited), torch.inference_mode():
        checkpoint = job/"progression.json"
        status = dict(dernier_point=read(checkpoint)["dernier_point"] if checkpoint.exists() else inherited,
                      seed=settings.seed, mode=settings.mode)
        translator = None

        def start_batch(value):
            nonlocal translator
            if translator is None:
                notify(100*status["dernier_point"]/(len(texts)*len(langs)), f"Chargement sur {card}…")
                key = (settings.mode, beams)
                if session.get("key") != key:
                    session.pop("translator", None)
                    session["translator"] = make_translator(device, tokenizer, settings.mode,
                                                             final=settings.dst, beams=beams)
                    session["key"] = key
                translator = session["translator"]
            # Charger les poids avant d'initialiser le tirage du premier lot à reprendre.
            torch.manual_seed(value)

        def translate(*args, **kwargs):
            return translator(*args, **kwargs)

        def progress(s):
            notify(s["pourcentage"], f'{card}   ·   {s["passage"]}/{len(langs)}   '
                   f'{s["source"]} → {s["cible"]}   ·   {s["traites"]}/{s["total"]}   ·   '
                   f'Boucles {s["boucles"]} · Réessais {s["tentatives"]} · Replis {s["replis"]}')

        result = process(job, texts, langs, translate, start_batch, status, source=settings.src,
                         base_seed=settings.seed, contexts=contexts, legacy=legacy, inherited=inherited,
                         batch_size=settings.batch, paused=paused, progress=progress, keep_empty=True,
                         short_labels=settings.steps > 1, on_pass=on_pass, name_mask=name_mask)
        return dict(zip(texts, result, strict=True)), dict(status, languages=langs)


def check_input(path, base):
    if path.is_dir() and (base.resolve().is_relative_to(path.resolve())
                          or any((base/child).resolve().is_relative_to(path.resolve())
                                 for child in ("jobs", "results"))):
        raise ValueError("Sélectionne un dossier source distinct du dossier de travail")


def discover_romfs(path, base=LOCAL):
    if not path.is_dir() or linked(path):
        raise ValueError("Dossier RomFS attendu. Choisis une arborescence déjà extraite.")
    check_input(path, base)
    return candidates(path)


def reuse_mapping(path, texts):
    if (not eligible(Path(path.name), (".json",)) or linked(path)
            or not path.is_file() or path.stat().st_size > 64 << 20):
        raise ValueError("Export JSON local attendu")
    from formats import unique_object
    data = json.loads(path.read_text("utf-8-sig"), object_pairs_hook=unique_object)
    if (not isinstance(data, dict) or data.keys() != set(texts)
            or any(not isinstance(v, str) or not v.strip() or len(v) > 8192 for v in data.values())):
        raise ValueError("L'export doit couvrir exactement les textes de la source")
    return data


def execute(settings, action="inspect", notify=lambda *_: None, paused=lambda: False, base=LOCAL,
            *, short_preview=False):
    s = settings
    is_folder = s.game == ROMFS_FOLDER
    if (s.game not in (GENERIC, ROMFS_FOLDER) or (not is_folder and s.fmt not in FORMATS)
            or s.output not in (ROMFS, PATCH)
            or action not in ("inspect", "preview", "export") or not 1 <= s.batch <= 256):
        raise ValueError("Paramètres invalides")
    if is_folder and (s.output != ROMFS or not s.path.is_dir()):
        raise ValueError("Dossier RomFS attendu avec une sortie en mod séparé.")
    if not s.reuse:
        variable = s.mode in ("chaos", "comedy") and s.steps > 1
        seed = (last_seed(base) if s.seed is None else s.seed) if variable else REFERENCE_SEED
        if not valid_seed(seed):
            raise ValueError(f"Graine attendue entre 0 et {SEED_LIMIT-1}.")
        s = replace(s, seed=seed)
        route(s.src, s.dst, s.steps, "chaos" if s.mode == "comedy" else s.mode, s.seed)
    comedy_mode = s.mode == "comedy" and not s.reuse and action != "inspect"
    if comedy_mode:
        from comedy import validate
        validate(s)
    check_input(s.path, base)
    notify(0, "Lecture et contrôle des fichiers…")
    suffixes = RESOURCES if is_folder else FORMATS[s.fmt]
    neighbors = Neighbors()
    with source(s.path, suffixes) as root:
        docs, unique = [], {}
        if is_folder:
            for doc in load_selection(root, s.selection, s.field, s.column):
                segments = {}
                try:
                    doc.transform(lambda text: segments.setdefault(text, neighbors.add(text)),
                                  reset=neighbors.reset)
                except (ValueError, KeyError, IndexError, struct.error, csv.Error) as exc:
                    raise ValueError("Ressource RomFS incompatible — " + doc.name.as_posix()) from exc
                if segments:
                    unique.update(segments)
                    docs.append(doc)
        else:
            docs = load_documents(root, s.fmt, s.field)
            for doc in docs:
                doc.transform(lambda text: unique.setdefault(text, neighbors.add(text)),
                              reset=neighbors.reset)
        if not unique or len(unique) > 250000:
            raise ValueError("Aucun texte ou plus de 250 000 segments. Vérifie le champ et le format.")
        texts = list(unique)
        short = [t for t in texts if short_text(t)]
        samples, complete = examples(texts)
        if short_preview and short and action == "preview":
            samples = sorted(short, key=lambda t: (len(t.split()), len(t) == 1))[:3]
        summary = dict(count=len(texts), files=len(docs),
                       samples=[(t, "") for t in samples], complete_samples=complete, output=None)
        summary["short_count"] = len(short)
        summary["short_preview"] = bool(short_preview and short and action == "preview")
        packed = sum(doc.packed_messages for doc in docs)
        if packed:
            summary["packed_msbt"] = packed
        if is_folder:
            summary["paths"] = [doc.name.as_posix() for doc in docs]
            summary["formats"] = sorted({doc.fmt for doc in docs})
        if action == "inspect":
            from glossary import discover
            rejected = set()
            summary["names"] = discover(texts, rejected=rejected)
            summary["rejected_names"] = sorted(rejected)
            summary["corpus"] = corpus_id(texts)
            summary["saved_seed"] = saved_seed(base/"jobs", summary["corpus"])
            return summary
        if paused():
            raise InterruptedError("Opération suspendue")
        selected = samples if action == "preview" else texts
        vary_short = not s.reuse and s.steps > 1
        if s.rewrite or comedy_mode:
            from rewrite import check_model_files, rewrite
            check_model_files()
        if s.reuse:
            mapping = reuse_mapping(s.reuse, unique)
            stats = {"mode": "réutilisation"}
        else:
            if variable:
                base.mkdir(parents=True, exist_ok=True)
                write(base/"chaos-seed.json", s.seed)
                summary["seed"] = s.seed
            if comedy_mode:
                from comedy import run
                mapping, stats = run(s, texts, selected, neighbors, base, notify, paused, action == "preview")
            else:
                report_progress = (lambda n, msg: notify(n * .75, msg)) if s.rewrite else notify
                mapping, stats = model_run(s, selected, base/"jobs", report_progress, paused,
                                           action == "preview", neighbors.for_texts(selected))
            guard = "CSV" if any(doc.fmt in ("CSV", "TSV") for doc in docs) else s.fmt
            stats["segments_conserves"] = check_generated(mapping, guard)
        if s.rewrite and not comedy_mode:
            drafts = {key: mapping[key] for key in selected}
            report_progress = notify if s.reuse else (lambda n, msg: notify(75 + n * .25, msg))
            mapping, stats["rewrite"] = rewrite(drafts, s.dst, s.device, s.batch, base, report_progress,
                                                paused, vary_short=vary_short, source_lang=s.src)
            guard = "CSV" if any(doc.fmt in ("CSV", "TSV") for doc in docs) else s.fmt
            stats["rewrite"]["protected"] = len(check_generated(mapping, guard))
        if not s.reuse:
            labels = short if action == "export" else [t for t in samples if short_text(t)]
            if vary_short and not comedy_mode:
                language = s.src if s.src == s.dst else None
                for text in labels:
                    action_name = action_variant(text, language, mapping[text])
                    if action_name:
                        mapping[text] = action_name
                    elif not label_candidate(text, mapping[text], language):
                        mapping[text] = text
            similar = sum(similar_label(t, mapping[t]) for t in labels)
            stats["short"] = dict(total=len(labels), changed=len(labels)-similar, similar=similar)
        summary["samples"] = [(t, mapping[t]) for t in samples]
        if comedy_mode:
            summary["sample_choices"] = {t: stats["audit"][t] for t in samples}
        summary["stats"] = stats
        if action == "preview":
            return summary
        if paused():
            raise InterruptedError("Pause avant export")
        notify(100, "Écriture et relecture…")
        outputs = base/"results"
        outputs.mkdir(parents=True, exist_ok=True)
        tmp = Path(mkdtemp(prefix=".en-cours-", dir=outputs))
        dest = tmp/"export"/("Bad Game Translator/romfs" if s.output == ROMFS else "patch")
        for doc in docs:
            doc.transform(mapping.__getitem__, dest)
        if comedy_mode:
            write(tmp/"variantes.json", stats.pop("audit"))
        write(tmp/"traductions.json", mapping)
        if is_folder:
            stats["paths"] = summary["paths"]
        write(tmp/"bilan.json", dict(format=summary.get("formats", s.fmt), files=summary["files"],
                                     count=len(texts), stats=stats))
        result = tmp.with_name("BGT-"+tmp.name.removeprefix(".en-cours-"))
        tmp.rename(result)
        summary["output"] = result
        return summary
