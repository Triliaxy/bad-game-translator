"""Bounded Yaz0 streams and SARC message archives. No member is extracted to disk."""
from dataclasses import dataclass
from pathlib import Path
import struct

from archives import MAX_FILE, MAX_FILES, MAX_TOTAL, PRIVATE, eligible, safe_name

PACKED = (".szs", ".sarc", ".yaz0")
MAX_INDEX = 1 << 20
MSBT = b"MsgStdBn"


def decoded_size(data):
    if len(data) < 16 or data[:4] != b"Yaz0":
        raise ValueError("Yaz0 — en-tête incomplet")
    size = int.from_bytes(data[4:8], "big")
    if not 0 < size <= MAX_FILE:
        raise ValueError("Yaz0 — taille décompressée excessive ou nulle")
    return size


def decode_yaz0(data, prefix=None):
    """Stop after the requested prefix when reading an archive directory."""
    size = decoded_size(data)
    end = size if prefix is None else min(prefix, size)
    out = bytearray()
    pos = 16
    try:
        while len(out) < end:
            flags = data[pos]
            pos += 1
            for bit in range(7, -1, -1):
                if len(out) >= end:
                    break
                if flags & (1 << bit):
                    out.append(data[pos])
                    pos += 1
                    continue
                a, b = data[pos], data[pos+1]
                pos += 2
                distance = ((a & 15) << 8 | b) + 1
                length = (a >> 4) + 2
                if length == 2:
                    length = data[pos] + 18
                    pos += 1
                if distance > len(out) or len(out) + length > size:
                    raise ValueError("Yaz0 — référence hors limites")
                # A run can overlap itself, including a one-byte repeat.
                start = len(out) - distance
                run = out[start:start+length]
                if distance < length:
                    run = (run * ((length+distance-1)//distance))[:length]
                out.extend(run)
    except IndexError as exc:
        raise ValueError("Yaz0 — flux tronqué") from exc
    return bytes(out[:end])


def encode_yaz0(raw, header):
    """Greedy LZ matches in a 4 KiB window. Keep the original alignment fields."""
    if not 0 < len(raw) <= MAX_FILE or len(header) != 16 or header[:4] != b"Yaz0":
        raise ValueError("Yaz0 — taille ou en-tête invalide")
    out = bytearray(header)
    struct.pack_into(">I", out, 4, len(raw))
    last = [-1] * 65536
    pos = 0
    while pos < len(raw):
        flag = len(out)
        out.append(0)
        for bit in range(7, -1, -1):
            if pos == len(raw):
                break
            length = 0
            limit = min(273, len(raw)-pos)
            if limit >= 3:
                slot = ((raw[pos] * 251 + raw[pos+1]) * 251 + raw[pos+2]) & 65535
                ref, last[slot] = last[slot], pos
                if 0 <= ref and pos-ref <= 4096:
                    while length < limit and raw[ref+length] == raw[pos+length]:
                        length += 1
            if length < 3:
                out[flag] |= 1 << bit
                out.append(raw[pos])
                pos += 1
            else:
                distance = pos-ref-1
                if length < 18:
                    out.extend(((length-2) << 4 | distance >> 8, distance & 255))
                else:
                    out.extend((distance >> 8, distance & 255, length-18))
                pos += length
        if len(out) > MAX_FILE:
            raise ValueError("Yaz0 — sortie trop volumineuse")
    return bytes(out)


@dataclass(frozen=True)
class Entry:
    node: int
    path: Path | None
    start: int
    end: int

    @property
    def message(self):
        return self.path is not None and eligible(self.path, (".msbt",))


def header(data, size):
    if len(data) < 20 or data[:4] != b"SARC" or data[6:8] not in (b"\xff\xfe", b"\xfe\xff"):
        raise ValueError("SARC — en-tête non reconnu")
    order = "<" if data[6] == 255 else ">"
    length, _, declared, base, version = struct.unpack_from(order+"HHIIH", data, 4)
    if (length != 20 or version != 0x100 or size != declared
            or not 40 <= base <= min(MAX_INDEX, size) or size > MAX_FILE):
        raise ValueError("SARC — version, taille ou table non prise en charge")
    return order, base


def directory(data, size):
    order, base = header(data, size)
    if len(data) < base or data[20:24] != b"SFAT":
        raise ValueError("SARC — table SFAT absente")
    length, count = struct.unpack_from(order+"HH", data, 24)
    table = 32 + 16 * count
    if (length != 12 or count > MAX_FILES or table+8 > base or data[table:table+4] != b"SFNT"
            or struct.unpack_from(order+"H", data, table+4)[0] != 8):
        raise ValueError("SARC — table des noms invalide ou trop d’entrées")
    entries, seen = [], set()
    for node in range(32, table, 16):
        attr, start, end = struct.unpack_from(order+"III", data, node+4)
        if not start <= end <= size-base:
            raise ValueError("SARC — plage de données invalide")
        name = None
        if attr:
            offset = table+8 + 4*(attr & 0xffffff)
            stop = data.find(b"\0", offset, min(base, offset+2049))
            if stop < 0:
                raise ValueError("SARC — nom manquant ou trop long")
            try:
                name = safe_name(data[offset:stop].decode("utf8"))
            except ValueError as exc:
                raise ValueError("SARC — nom incompatible") from exc
            key = name.as_posix().casefold()
            if key in seen or any(PRIVATE.search(p) for p in name.parts):
                raise ValueError("SARC — nom réservé ou en double")
            seen.add(key)
        entries.append(Entry(node, name, base+start, base+end))
    entries.sort(key=lambda e: (e.start, e.end))
    if any(a.end > b.start for a, b in zip(entries, entries[1:])):
        raise ValueError("SARC — données superposées")
    return entries


@dataclass
class Scan:
    """Bound the aggregate index work independently of the selected payloads."""
    remaining: int = MAX_TOTAL

    def reserve(self, size):
        if size > self.remaining:
            raise ValueError("Limite d’analyse des archives. Sélectionne un sous-dossier de langue.")
        self.remaining -= size

    def contains_messages(self, path):
        size = path.stat().st_size
        if not 0 < size <= MAX_FILE:
            return False
        self.reserve(64)
        with path.open("rb") as stream:
            start = stream.read(64)
            compressed = start.startswith(b"Yaz0")
            try:
                if compressed:
                    size = decoded_size(start)
                    start = decode_yaz0(start, 20)
                    if start.startswith(MSBT):
                        return True
                _, base = header(start, size)
            except ValueError:
                # Unrelated assets and unsupported containers are common in a RomFS.
                return False
            self.reserve(base)
            stream.seek(0)
            try:
                # The largest encoded prefix consists entirely of literal bytes.
                prefix = (decode_yaz0(stream.read(16+base+(base+7)//8), base)
                          if compressed else stream.read(base))
                return any(e.message for e in directory(prefix, size))
            except ValueError:
                return False


@dataclass
class Archive:
    raw: bytes
    wrapper: bytes
    entries: list[Entry]

    @classmethod
    def read(cls, data, limit=MAX_FILE):
        compressed = data.startswith(b"Yaz0")
        size = decoded_size(data) if compressed else len(data)
        if max(len(data), size) > min(MAX_FILE, limit):
            raise ValueError("Limite de décompression atteinte")
        raw = decode_yaz0(data) if compressed else data
        if compressed and raw.startswith(MSBT):
            return cls(raw, data[:16], [])
        entries = directory(raw, len(raw))
        if not any(e.message for e in entries):
            raise ValueError("SARC — aucun fichier MSBT nommé")
        return cls(raw, data[:16] if compressed else b"", entries)

    def messages(self):
        if not self.entries:
            yield None, self.raw
        for e in self.entries:
            if e.message:
                yield e, self.raw[e.start:e.end]

    def rebuild(self, changes):
        if not self.entries:
            return changes.get(None, self.raw)
        if not changes:
            return self.raw
        order, base = header(self.raw, len(self.raw))
        # Keep hashes, flags, name offsets, unknown records and physical ordering.
        out = bytearray(self.raw[:base])
        combined = base
        for e in self.entries:
            combined |= e.start
        common = combined & -combined
        for e in self.entries:
            value = changes.get(e)
            if value is None:
                value = self.raw[e.start:e.end]
            # Opaque resources can have stricter alignment than a message.
            alignment = common if e.message else e.start & -e.start
            padding = -len(out) % alignment
            if len(out)+padding+len(value) > MAX_FILE:
                raise ValueError("SARC — sortie trop volumineuse")
            out.extend(bytes(padding))
            start = len(out) - base
            out.extend(value)
            struct.pack_into(order+"II", out, e.node+8, start, len(out)-base)
        tail = self.raw[self.entries[-1].end:]
        if len(out)+len(tail) > MAX_FILE:
            raise ValueError("SARC — sortie trop volumineuse")
        out.extend(tail)
        struct.pack_into(order+"I", out, 8, len(out))
        return bytes(out)

    def write(self, target, changes):
        raw = self.rebuild(changes)
        packed = encode_yaz0(raw, self.wrapper) if self.wrapper else raw
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(packed)
        saved = target.read_bytes()
        checked = Archive.read(saved)
        if saved != packed or checked.raw != raw or checked.wrapper[8:] != self.wrapper[8:]:
            raise ValueError("Échec du contrôle Yaz0/SARC")
        previous = {e.node: e for e in self.entries}
        if len(checked.entries) != len(previous):
            raise ValueError("Échec du contrôle des entrées SARC")
        for entry in checked.entries:
            old = previous[entry.node]
            expected = changes.get(old)
            if expected is None:
                expected = self.raw[old.start:old.end]
            if old.path != entry.path or expected != raw[entry.start:entry.end]:
                raise ValueError("Échec du contrôle des données SARC")
