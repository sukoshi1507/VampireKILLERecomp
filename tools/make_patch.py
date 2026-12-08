#!/usr/bin/env python3
"""Génère release/ : patch BPS (ROM MSX2 -> build/VampireKiller_MD_FM.md) et notice.

usage: make_patch.py            (lancer tools/build.py avant)
Le patch est réappliqué en mémoire et comparé à la ROM avant d'être écrit.
"""
import hashlib
import struct
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE_SHA = "99eabaaeb2b6c02220e131043d5a6401d0d8c5f413d89204547adcc04d65e7e2"
NAME = "VampireKiller_MD_FM_5Customs"
MIN_MATCH = 6
DEPTH = 24  # candidats essayés par position


def number(n):
    out = bytearray()
    while True:
        low = n & 0x7F
        n >>= 7
        if not n:
            out.append(0x80 | low)
            return bytes(out)
        out.append(low)
        n -= 1


def common(a, i, b, j, limit):
    """Longueur du préfixe commun de a[i:] et b[j:], au plus limit."""
    n, step = 0, 32
    while n + step <= limit and a[i + n:i + n + step] == b[j + n:j + n + step]:
        n += step
        step = min(step * 2, 4096)
    while n < limit and a[i + n] == b[j + n]:
        n += 1
    return n


def encode(source, target):
    in_source, in_target = {}, {}
    for i in range(len(source) - MIN_MATCH + 1):
        in_source.setdefault(source[i:i + MIN_MATCH], []).append(i)

    out = bytearray(b"BPS1" + number(len(source)) + number(len(target)) + number(0))
    relative = [0, 0]  # curseurs SourceCopy et TargetCopy
    literal = 0        # début des octets non encore émis
    p, size = 0, len(target)

    def remember(i):
        chain = in_target.setdefault(target[i:i + MIN_MATCH], [])
        chain.append(i)
        if len(chain) > DEPTH:
            del chain[0]

    def action(kind, length):
        out.extend(number((length - 1) << 2 | kind))

    def flush(end):
        if end > literal:
            action(1, end - literal)
            out.extend(target[literal:end])

    while p < size:
        limit = size - p
        key = target[p:p + MIN_MATCH]
        best, kind, origin = 0, None, 0
        if p < len(source):
            n = common(source, p, target, p, min(limit, len(source) - p))
            if n >= MIN_MATCH:
                best, kind, origin = n, 0, p
        for i in in_source.get(key, [])[:DEPTH]:
            n = common(source, i, target, p, min(limit, len(source) - i))
            if n > best:
                best, kind, origin = n, 2, i
        near = [p - 1, p - 2, p - 4] if p >= 4 else []
        for i in near + in_target.get(key, [])[::-1]:
            n = common(target, i, target, p, limit)  # le recouvrement est permis
            if n > best:
                best, kind, origin = n, 3, i
        if best < MIN_MATCH:
            remember(p)
            p += 1
            continue
        flush(p)
        action(kind, best)
        if kind:
            slot = kind - 2
            delta = origin - relative[slot]
            out.extend(number(abs(delta) << 1 | (delta < 0)))
            relative[slot] = origin + best
        for i in range(p, p + min(best, 512)):
            remember(i)
        p += best
        literal = p
    flush(size)
    out.extend(struct.pack("<II", zlib.crc32(source), zlib.crc32(target)))
    out.extend(struct.pack("<I", zlib.crc32(out)))
    return bytes(out)


def apply(patch, source):
    """Décodeur indépendant de l'encodeur, pour la vérification."""
    pos = 4

    def read():
        nonlocal pos
        value, shift = 0, 1
        while True:
            x = patch[pos]
            pos += 1
            value += (x & 0x7F) * shift
            if x & 0x80:
                return value
            shift <<= 7
            value += shift

    assert patch[:4] == b"BPS1" and zlib.crc32(patch[:-4]) == struct.unpack("<I", patch[-4:])[0]
    assert read() == len(source)
    size = read()
    metadata = read()  # à lire avant : read() avance aussi pos
    pos += metadata
    out, relative = bytearray(), [0, 0]
    while pos < len(patch) - 12:
        word = read()
        kind, length = word & 3, (word >> 2) + 1
        if kind == 0:
            out += source[len(out):len(out) + length]
        elif kind == 1:
            out += patch[pos:pos + length]
            pos += length
        else:
            d = read()
            slot = kind - 2
            relative[slot] += -(d >> 1) if d & 1 else d >> 1
            if kind == 2:
                out += source[relative[0]:relative[0] + length]
            else:
                for k in range(length):
                    out.append(out[relative[1] + k])
            relative[slot] += length
    assert len(out) == size
    assert struct.unpack("<II", patch[-12:-4]) == (zlib.crc32(source), zlib.crc32(bytes(out)))
    return bytes(out)


def describe(data):
    return (f"  Taille  : {len(data)} octets\n  CRC32   : {zlib.crc32(data):08X}\n"
            f"  SHA-256 : {hashlib.sha256(data).hexdigest()}\n")


def source_rom():
    """ROM MSX2 d'origine, lue dans le zip à la racine du projet."""
    with zipfile.ZipFile(next(ROOT.glob("*RC-744].zip"))) as z:
        source = z.read(next(n for n in z.namelist() if n.lower().endswith(".rom")))
    assert hashlib.sha256(source).hexdigest() == SOURCE_SHA, "ROM MSX2 inattendue"
    return source


def main():
    source = source_rom()
    target = (ROOT / "build/VampireKiller_MD_FM.md").read_bytes()

    patch = encode(source, target)
    assert apply(patch, source) == target, "le patch ne redonne pas la ROM"

    release = ROOT / "release"
    release.mkdir(exist_ok=True)
    (release / f"{NAME}.bps").write_bytes(patch)
    # le CRC32 d'un fichier BPS complet est une constante : seul le SHA-256 l'identifie
    notes = f"""Vampire Killer - MSX2 vers Mega Drive, édition FM
==================================================

Appliquer {NAME}.bps (avec Flips, par exemple) à la ROM MSX2 :
Akumajyo Drakyula. Vampire Killer (1986)(Konami)(JP)[RC-744].rom

Crédits
  Jeu original : Konami
  Portage MSX2 vers Mega Drive, Son FM, menu, god mode, choix du niveau : 5Customs

Menu de démarrage
  Haut / Bas      : son FM ou PSG d'origine
  Gauche / Droite : niveau de départ (00 à 18), prévu à l'origine pour
                    コナミのゲームを10倍楽しむカートリッジ
  Haut Haut Bas Bas Gauche Droite Gauche Droite B A : god mode
  Start           : jouer

Testé en émulation seulement, pas sur console réelle.

ROM MSX2 de départ
{describe(source)}
ROM Mega Drive obtenue
{describe(target)}
Patch
  Taille  : {len(patch)} octets
  SHA-256 : {hashlib.sha256(patch).hexdigest()}
"""
    (release / "LISEZMOI.txt").write_text(notes, encoding="utf-8")
    print(f"release/{NAME}.bps : {len(patch)} octets, vérifié")


if __name__ == "__main__":
    main()
