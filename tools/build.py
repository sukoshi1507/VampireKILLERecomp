#!/usr/bin/env python3
"""Construit build/VampireKiller_MD_FM.md à partir de la ROM MSX2 et de src/base.bps.

Requiert sdcc (sdasz80, sdldz80, sdobjcopy) et les binutils m68k-elf.
"""
import hashlib
import math
import random
import struct
import subprocess
from pathlib import Path

from make_patch import apply, source_rom

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
BASE_SHA = "844f21482f2c703590ee5fdb5c988788737637fbb8a685df38dbb729a210e995"
CODE_AT = 0x230000           # zone vierge de la ROM de base
SAMPLES_AT = 0x0C00          # dans la RAM Z80
RATE = 53267 / 6             # timer A : TA = 1018


def instrument(feedback, ops):
    """ops : opérateurs 1, 3, 2, 4 -> (DT/MUL, TL ou None, AR, D1R, D2R, SL/RR)."""
    pairs = [(0xB0, feedback << 3 | 4)]  # algorithme 4 : porteuses 2 et 4
    for slot, (mul, tl, ar, d1r, d2r, slrr) in zip((0, 4, 8, 12), ops):
        pairs += [(0x30 + slot, mul), (0x50 + slot, ar), (0x60 + slot, d1r),
                  (0x70 + slot, d2r), (0x80 + slot, slrr), (0x90 + slot, 0)]
        if tl is not None:
            pairs.append((0x40 + slot, tl))
    return pairs


PATCHES = [
    instrument(5, [(0x71, 0x20, 0x1F, 8, 2, 0x38), (0x32, 0x2A, 0x1F, 6, 2, 0x28),
                   (0x01, None, 0x1F, 0, 0, 0x0A), (0x31, None, 0x1F, 0, 0, 0x0A)]),  # lead
    instrument(3, [(0x01, 0x26, 0x1F, 10, 2, 0x48), (0x03, 0x34, 0x1F, 8, 2, 0x38),
                   (0x01, None, 0x1F, 0, 0, 0x0A), (0x71, None, 0x1F, 0, 0, 0x0A)]),  # accompagnement
    instrument(4, [(0x01, 0x1A, 0x1F, 12, 3, 0x58), (0x00, 0x28, 0x1F, 8, 2, 0x38),
                   (0x01, None, 0x1F, 0, 0, 0x0B), (0x31, None, 0x1F, 0, 0, 0x0B)]),  # basse
]
# police 5x7 du menu : 7 lignes de 5 bits par caractère
GLYPHS = {
    "A": "0E 11 11 1F 11 11 11", "B": "1E 11 11 1E 11 11 1E", "C": "0E 11 10 10 10 11 0E",
    "D": "1E 11 11 11 11 11 1E", "E": "1F 10 10 1E 10 10 1F", "F": "1F 10 10 1E 10 10 10",
    "G": "0E 11 10 17 11 11 0F", "H": "11 11 11 1F 11 11 11", "I": "0E 04 04 04 04 04 0E",
    "<": "02 04 08 10 08 04 02",
    "0": "0E 11 13 15 19 11 0E", "1": "04 0C 04 04 04 04 0E", "2": "0E 11 01 02 04 08 1F",
    "3": "1F 02 04 02 01 11 0E", "4": "02 06 0A 12 1F 02 02", "5": "1F 10 1E 01 01 11 0E",
    "6": "06 08 10 1E 11 11 0E", "7": "1F 01 02 04 08 08 08", "8": "0E 11 11 0E 11 11 0E",
    "9": "0E 11 11 0F 01 02 0C",
    "J": "07 02 02 02 02 12 0C", "K": "11 12 14 18 14 12 11", "L": "10 10 10 10 10 10 1F",
    "M": "11 1B 15 15 11 11 11", "N": "11 19 15 13 11 11 11", "O": "0E 11 11 11 11 11 0E",
    "P": "1E 11 11 1E 10 10 10", "R": "1E 11 11 1E 14 12 11", "S": "0F 10 10 0E 01 01 1E",
    "T": "1F 04 04 04 04 04 04", "U": "11 11 11 11 11 11 0E", "V": "11 11 11 11 11 0A 04",
    "X": "11 11 0A 04 0A 11 11", "Y": "11 11 0A 04 04 04 04",
    ":": "00 04 00 00 00 04 00", "/": "01 01 02 04 08 10 10", "+": "00 04 04 1F 04 04 00",
    ">": "08 04 02 01 02 04 08",
}


def font():
    """Tuiles 4 bpp pour les codes ASCII 32 à 95, couleur 1."""
    out = bytearray()
    for code in range(32, 96):
        rows = [int(r, 16) for r in GLYPHS.get(chr(code), "00 " * 7).split()] + [0]
        for row in rows:
            pixels = [row >> (4 - x) & 1 for x in range(5)]
            pixels = [0] + pixels + [0, 0]
            out += bytes(pixels[x] << 4 | pixels[x + 1] for x in range(0, 8, 2))
    return bytes(out)


LEVELS = [0x0E, 0x16, 0x08]  # atténuation de base par instrument

YMSETUP = [(0, 0x22, 0), (0, 0x24, 0xFE), (0, 0x25, 0x02), (0, 0x27, 0x15)]
YMSETUP += [(0, 0x28, ch) for ch in (0, 1, 2, 4, 5, 6)]
YMSETUP += [(0, 0x2A, 0x80), (0, 0x2B, 0x80)]
# stéréo : FM1-3 au centre, doublure de A à droite, de B à gauche, DAC au centre
YMSETUP += [(0, 0xB4, 0xC0), (0, 0xB5, 0xC0), (0, 0xB6, 0xC0),
            (1, 0xB4, 0x40), (1, 0xB5, 0x80), (1, 0xB6, 0xC0)]


def drum(seconds, wave_at):
    rnd = random.Random(1986)
    n = int(seconds * RATE)
    out = bytearray()
    for i in range(n):
        v = wave_at(i / RATE, rnd) * min(1.0, (n - i) / 64)  # fondu final
        out.append(max(0, min(255, round(128 + v * 118))))
    out.append(128)
    return bytes(out)


def kick(t, rnd):
    phase = 2 * math.pi * (48 * t + 130 / 28 * (1 - math.exp(-28 * t)))
    return math.sin(phase) * math.exp(-24 * t)


def snare(t, rnd):
    return (0.65 * rnd.uniform(-1, 1) * math.exp(-28 * t)
            + 0.45 * math.sin(2 * math.pi * 190 * t) * math.exp(-35 * t))


previous = [0.0]


def hat(t, rnd):
    x = rnd.uniform(-1, 1)
    y = (x - previous[0]) / 2  # passe-haut
    previous[0] = x
    return 0.6 * y * math.exp(-90 * t)


def db(data):
    return "".join("        .db     " + ",".join(f"0x{b:02X}" for b in data[i:i + 16]) + "\n"
                   for i in range(0, len(data), 16))


def z80_binary():
    drums = [drum(0.11, kick), drum(0.13, snare), drum(0.045, hat)]
    table, at = b"", SAMPLES_AT
    for d in drums:
        table += struct.pack("<HH", at, len(d))
        at += len(d)
    assert at < 0x1E00, "les échantillons débordent sur la pile"
    assert len({len(p) for p in PATCHES}) == 1
    # fnum (bloc 2) pour une période AY de 1024 à 2047, par pas de 2
    freq = b"".join(struct.pack("<H", round(4403960 / (1025 + 2 * i) / 4)) for i in range(512))

    source = f"PATCHLEN = {len(PATCHES[0]) * 2}\nYMCOUNT = {len(YMSETUP)}\n"
    source += (ROOT / "src/driver.z80").read_text()
    source += "freqtab:\n" + db(freq)
    source += "patches:\n" + db(bytes(v for p in PATCHES for pair in p for v in pair))
    source += "levels:\n" + db(bytes(LEVELS))
    source += "samptab:\n" + db(table)
    source += "ymsetup:\n" + db(bytes(v for t in YMSETUP for v in t))
    source += "codeend:\n"
    (BUILD / "driver_full.s").write_text(source)
    run("sdasz80", "-los", "driver_full.rel", "driver_full.s")
    run("sdldz80", "-i", "driver_full.ihx", "driver_full.rel")
    run("sdobjcopy", "-I", "ihex", "-O", "binary", "driver_full.ihx", "code.bin")
    code = (BUILD / "code.bin").read_bytes()
    assert len(code) <= SAMPLES_AT, f"code Z80 trop gros ({len(code)})"
    blob = code.ljust(SAMPLES_AT, b"\0") + b"".join(drums)
    (BUILD / "z80.bin").write_bytes(blob)
    return len(code), len(blob)


def run(*command):
    subprocess.run(command, cwd=BUILD, check=True)


def main():
    BUILD.mkdir(exist_ok=True)
    rom = bytearray(apply((ROOT / "src/base.bps").read_bytes(), source_rom()))
    assert hashlib.sha256(rom).hexdigest() == BASE_SHA, "ROM de base inattendue"

    code_len, blob_len = z80_binary()
    (BUILD / "font.bin").write_bytes(font())
    run("m68k-elf-as", "-m68000", "-o", "relay.o", str(ROOT / "src/relay.s"))
    run("m68k-elf-ld", "-Ttext", hex(CODE_AT), "-e", "hook", "-o", "relay.elf", "relay.o")
    run("m68k-elf-objcopy", "-O", "binary", "relay.elf", "relay.bin")
    relay = (BUILD / "relay.bin").read_bytes()
    nm = subprocess.run(["m68k-elf-nm", "relay.elf"], cwd=BUILD, check=True,
                        capture_output=True, text=True).stdout
    menu = next(int(line.split()[0], 16) for line in nm.splitlines() if line.endswith(" T menu"))

    assert set(rom[CODE_AT:CODE_AT + len(relay)]) == {0xFF}
    rom[CODE_AT:CODE_AT + len(relay)] = relay
    # $429A (une fois par tick) -> relais
    assert rom[0x429A:0x42A4] == bytes.fromhex("48e7e080123900ffd347")
    rom[0x429A:0x42A0] = struct.pack(">HI", 0x4EF9, CODE_AT)
    # $439C-$4441 est un ancien code jamais appelé : on y loge deux trampolines.
    # $4398 (sortie PSG) : exécutée seulement si MODE ($FFD302) vaut PSG
    assert rom[0x4398:0x439C] == bytes.fromhex("60000162")
    rom[0x4398:0x439A] = bytes.fromhex("6002")                   # bra.s $439C
    rom[0x439C:0x43A8] = (bytes.fromhex("4a3900ffd302")          # tst.b MODE
                          + struct.pack(">Hh", 0x6600, 0x44FC - 0x43A4)  # bne.w $44FC
                          + bytes.fromhex("4e75"))               # rts
    # démarrage : « bsr $0F9C » (init vidéo) -> menu, qui l'appelle lui-même
    rom[0x43A8:0x43AE] = struct.pack(">HI", 0x4EF9, menu)
    assert rom[0x270:0x274] == bytes.fromhex("61000d2a")
    rom[0x270:0x274] = struct.pack(">Hh", 0x6100, 0x43A8 - 0x272)
    checksum = sum(struct.unpack(f">{(len(rom) - 512) // 2}H", rom[512:])) & 0xFFFF
    rom[0x18E:0x190] = struct.pack(">H", checksum)

    out = BUILD / "VampireKiller_MD_FM.md"
    out.write_bytes(rom)
    print(f"{out} : code Z80 {code_len} o, bloc Z80 {blob_len} o, somme ${checksum:04X}")


if __name__ == "__main__":
    main()
