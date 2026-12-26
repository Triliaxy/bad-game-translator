"""Read and replace text in supported UTF-16LE MSBT files."""
import re
import struct


def u32(buf, i):
    return struct.unpack_from("<I", buf, i)[0]


def sections(data):
    signature = b"MsgStdBn"
    if (len(data) < 32 or data[:10] != signature + b"\xff\xfe" or data[12] != 1
            or u32(data, 18) != len(data)):
        raise ValueError("En-tête MSBT UTF-16LE invalide")
    offset = 32
    result = {}
    for _ in range(struct.unpack_from("<H", data, 14)[0]):
        if offset + 16 > len(data):
            raise ValueError("Section tronquée")
        name, size = struct.unpack_from("<4sI", data, offset)
        end = offset + 16 + size
        if end > len(data) or name in result:
            raise ValueError(f"Section invalide {name}")
        result[name] = data[offset + 16:end]
        offset = (end + 15) & ~15
    if offset != len(data):
        raise ValueError("Alignement MSBT inattendu")
    return result


def labels(buf, count):
    if count > 250000 or 4 + 8*u32(buf, 0) > len(buf):
        raise ValueError("Table de noms excessive")
    names = [[] for _ in range(count)]
    remaining = len(buf) // 5
    for group in range(u32(buf, 0)):
        n, pos = struct.unpack_from("<II", buf, 4 + group * 8)
        remaining -= n
        if remaining < 0:
            raise ValueError("Nombre de noms invalide")
        for _ in range(n):
            end = pos + 1 + buf[pos]
            names[u32(buf, end)].append(buf[pos+1:end].decode("utf8"))
            pos = end + 4
    return names


def parse_text(raw):
    # Les paramètres binaires peuvent eux-mêmes contenir des zéros.
    parts = []
    start = i = 0
    while i < len(raw):
        code = struct.unpack_from("<H", raw, i)[0]
        if code not in (0, 14, 15):
            i += 2
            continue
        if i > start:
            parts.append(raw[start:i].decode("utf-16le"))
        if code == 0:
            if i + 2 != len(raw):
                raise ValueError("Données après la fin du message")
            return parts
        end = i + (6 if code == 15 else 8 + struct.unpack_from("<H", raw, i+6)[0])
        parts.append({"control": raw[i:end].hex()})
        start = i = end
    raise ValueError("Message tronqué")


def messages(path, raw_data=None):
    data = sections(path.read_bytes() if raw_data is None else raw_data)
    buf = data[b"TXT2"]
    count = u32(buf, 0)
    if 4 + 4*count > len(buf):
        raise ValueError("Table TXT2 tronquée")
    names = labels(data[b"LBL1"], count)
    offsets = [*struct.unpack_from(f"<{count}I", buf, 4), len(buf)]
    if offsets[0] != 4 + 4 * count:
        raise ValueError("Table TXT2 inattendue")
    for i, (start, end) in enumerate(zip(offsets, offsets[1:])):
        if end <= start or end > len(buf):
            raise ValueError("Position TXT2 invalide")
        raw = buf[start:end]
        parts = parse_text(raw)
        rebuilt = b"".join(p.encode("utf-16le") if isinstance(p, str)
                           else bytes.fromhex(p["control"]) for p in parts) + b"\0\0"
        if raw != rebuilt:
            raise ValueError(f"Décodage non réversible {path}:{i}")
        text = "".join(p for p in parts if isinstance(p, str))
        yield dict(file=path.name, index=i, labels=names[i], parts=parts, text=text)


def encoded(parts):
    return b"".join(p.encode("utf-16le") if isinstance(p, str)
                    else bytes.fromhex(p["control"]) for p in parts) + b"\0\0"


def replace_txt(data, parts):
    tables = sections(data)
    if u32(tables[b"TXT2"], 0) != len(parts):
        raise ValueError("Nombre de messages modifié")
    new = bytearray(4 + 4*len(parts))
    struct.pack_into("<I", new, 0, len(parts))
    for i, row in enumerate(parts):
        struct.pack_into("<I", new, 4+i*4, len(new))
        new.extend(encoded(row))
    start = 32
    for name, old in tables.items():
        end = (start + 16 + len(old) + 15) & ~15
        if name == b"TXT2":
            out = bytearray(data[:start+16]) + new
            struct.pack_into("<I", out, start+4, len(new))
            out.extend(b"\xab" * (-len(out) % 16))
            out.extend(data[end:])
            struct.pack_into("<I", out, 18, len(out))
            return bytes(out)
        start = end
    raise ValueError("Section TXT2 absente")


def write_checked(data, target, parts):
    result = replace_txt(data, parts)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(result)
    saved = target.read_bytes()
    if saved != result:
        raise ValueError("Échec du contrôle de relecture")
    return verify_msbt(data, target, saved, parts)


def verify_msbt(data, target, saved, parts):
    after, before = sections(saved), sections(data)
    if (list(after) != list(before)
            or any(after[k] != b for k, b in before.items() if k != b"TXT2")):
        raise ValueError("Sections MSBT altérées")
    reread = list(messages(target, saved))
    if any(encoded(r["parts"]) != encoded(p) for r, p in zip(reread, parts, strict=True)):
        raise ValueError("Échec du contrôle de relecture")
    return reread
