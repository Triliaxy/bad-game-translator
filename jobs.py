"""Batch translation and checkpoints."""
import hashlib
import json
import time
from datetime import datetime

from quality import checked_batch, looping, retry_labels

BATCH = 200
LIMIT = 96


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    for attempt in range(10):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(.2)


def batch_output(translate, lines, src, dst):
    values, _, capped = translate(lines, src, dst, LIMIT)
    values = [value.strip() for value in values]
    retries = 0
    for _ in range(3):
        missing = [i for i, value in enumerate(values) if not value]
        if not missing:
            break
        retries += len(missing)
        new, _, cut = translate([lines[i] for i in missing], src, dst, LIMIT, retry=True)
        capped += cut
        for i, value in zip(missing, new, strict=True):
            values[i] = value.strip()
    return values, retries, capped


def batch_seed(base_seed, step, start):
    if base_seed == 42:
        return 42 + step * 10000 + start
    key = f"{base_seed}/{step}/{start}".encode("ascii")
    return int.from_bytes(hashlib.sha256(key).digest()[:8], "little")


def process(folder, texts, languages, translate, seed, status, *, source="fr",
            batch_size=BATCH, progress=None, paused=None, keep_empty=False, base_seed=42,
            contexts=None, legacy=None, inherited=0, short_labels=False, on_pass=None, name_mask=None):
    originals = texts
    total = len(texts) * len(languages)
    if contexts is not None and len(contexts) != len(texts):
        raise ValueError("Nombre de contextes incorrect")
    src = source
    sources = [source] * len(texts)
    # Legacy jobs sorted each pass by raw outputs, including any bad rows.
    # Preserve that ordering through the partially completed pass only.
    raw = list(texts) if inherited else None
    if inherited:
        status["operations_heritees"] = inherited
    done = 0
    for step, dst in enumerate(languages, 1):
        directory = folder / f"{step:03}-{dst}"
        directory.mkdir(exist_ok=True)
        sort_values = raw if done < inherited else texts
        order = sorted(range(len(texts)), key=lambda i: len(sort_values[i]))
        result = [None] * len(texts)
        for start in range(0, len(order), batch_size):
            if paused and paused():
                raise InterruptedError("En pause. Relance avec les mêmes réglages pour reprendre.")
            ids = order[start:start+batch_size]
            path = directory / f"{start//batch_size:03}.json"
            old = done < inherited
            if old:
                path = legacy / directory.name / path.name
            if old or path.exists():
                batch = read(path)
            else:
                seed(batch_seed(base_seed, step, start))
                lines = [texts[i] for i in ids]
                if contexts is not None:
                    hints = [contexts[i] for i in ids] if step == 1 else None
                    batch = checked_batch(translate, lines, [sources[i] for i in ids], dst, LIMIT, hints)
                    if short_labels and step == len(languages):
                        retry_labels(batch, [originals[i] for i in ids], lines,
                                     [sources[i] for i in ids], dst, translate, LIMIT,
                                     source if source == dst else None)
                    if name_mask:
                        # Skip only the damaged transfer. Keep the row's actual language
                        # so the next passage can continue from its last valid text.
                        damaged = [j for j, value in enumerate(batch["values"])
                                   if j not in batch["kept"] and not name_mask.intact(lines[j], value)]
                        batch["kept"].extend(damaged)
                        batch["name_skips"] = len(damaged)
                    batch["ids"] = ids
                else:
                    values, retries, capped = batch_output(translate, lines, src, dst)
                    batch = dict(ids=ids, values=values, retries=retries, capped=capped)
                if len(batch["values"]) != len(ids):
                    raise ValueError(f"Taille de lot incorrecte {path}")
                write(path, batch)
            if batch["ids"] != ids or not all(isinstance(s, str) for s in batch["values"]):
                raise ValueError(f"Lot incompatible {path}")
            if old:
                if done + len(ids) > inherited:
                    raise ValueError(f"Lot incompatible {path}")
                for i, value in zip(ids, batch["values"], strict=True):
                    raw[i] = value or raw[i]
                invalid = [pos for pos, value in enumerate(batch["values"]) if value and looping(value)]
                batch["loops"] = len(invalid)
                batch["kept"] = invalid + [pos for pos, v in enumerate(batch["values"]) if not v]
            kept = set(batch["kept"]) if contexts is not None else set()
            if not kept.issubset(range(len(ids))):
                raise ValueError(f"Lot incompatible {path}")
            for pos, (i, value) in enumerate(zip(ids, batch["values"], strict=True)):
                if pos in kept:
                    result[i] = texts[i]
                else:
                    result[i] = value or (texts[i] if keep_empty else "")
                    sources[i] = dst
            done += len(ids)
            if contexts is not None:
                if name_mask:
                    status["name_skips"] = status.get("name_skips", 0) + batch.get("name_skips", 0)
                status.update(boucles=status.get("boucles", 0) + batch.get("loops", 0),
                              tentatives=status.get("tentatives", 0) + batch.get("attempts", batch["retries"]),
                              replis=status.get("replis", 0) + len(kept))
                if short_labels:
                    status["short_retries"] = status.get("short_retries", 0) + batch.get("short_retries", 0)
                if done == total:
                    status["hors_cible"] = sum(language != dst for language in sources)
            status.update(passage=step, source=src, cible=dst, traites=done,
                          total=total, pourcentage=round(done*100/total, 3),
                          reprises_vides=status.get("reprises_vides", 0)+batch["retries"],
                          plafonds=status.get("plafonds", 0)+batch["capped"],
                          sorties_vides=status.get("sorties_vides", 0)+batch.get("empty", batch["values"].count("")))
            if done >= status.get("dernier_point", 0):
                status["dernier_point"] = done
                update(folder, status)
                if progress:
                    progress(status.copy())
                else:
                    print(status["maj"], step, src, dst, done, "/", total, flush=True)
        if None in result:
            raise RuntimeError("Passage incomplet")
        if on_pass:
            # Rows are back in input order. A fallback can retain an earlier language.
            on_pass(tuple(result), tuple(sources))
        src, texts = dst, result
    return texts


def update(folder, status):
    status["maj"] = datetime.now().astimezone().isoformat(timespec="seconds")
    write(folder / "progression.json", status)
