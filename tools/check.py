#!/usr/bin/env python3
"""Contrôle build/run/fm.{zram,trace,wav} : suivi des voies, batterie, justesse."""
import array
import math
import struct
import wave

dump = open("build/run/fm.zram", "rb").read()
frames = [dump[i:i + 8192] for i in range(0, len(dump), 8192)]
sym = {}
for line in open("build/driver_full.sym"):
    for part in line.split("|"):
        f = part.split()
        if len(f) >= 4 and f[0] == "2" and f[3] == "R":
            sym[f[1]] = int(f[2], 16)

follow = total = pending = 0
drums = {}
last = None
for z in frames[760:]:
    regs = z[sym["regs"]:sym["regs"] + 14]
    pending += z[0x1F0E]
    for c in range(3):
        per, vol, keyed, patch = struct.unpack_from("<HBBB", z, sym["voices"] + 6 * c)
        if keyed:
            total += 1
            follow += per == (regs[2 * c] | (regs[2 * c + 1] & 15) << 8) and vol == regs[8 + c] & 15
    ptr, left = struct.unpack_from("<HH", z, sym["dptr"])
    start = ptr + left  # fin de l'échantillon = son identité
    if left and (start != last or ptr < previous):
        drums[start] = drums.get(start, 0) + 1
    last, previous = start, ptr
print(f"voies actives suivies : {follow}/{total} ; images avec message non lu : {pending}")
print("frappes par échantillon (adresse de fin : nombre) :", {hex(k): v for k, v in sorted(drums.items())})

w = wave.open("build/run/fm.wav")
rate = w.getframerate()
mono = array.array("h", w.readframes(w.getnframes()))[0::2]


def power(freq, at, seconds=0.4):
    x = mono[int(at * rate):int((at + seconds) * rate)]
    k = 2 * math.cos(2 * math.pi * freq / rate)
    a = b = 0.0
    for v in x:
        a, b = v + k * a - b, a
    return math.sqrt(abs(a * a + b * b - k * a * b)) / len(x)


regs = frames[1060][sym["regs"]:sym["regs"] + 14]
for c in range(3):
    f = 111860.8 / (regs[2 * c] | (regs[2 * c + 1] & 15) << 8)
    best = max((power(f * 2 ** (s / 120), 17.6), s * 10) for s in range(-20, 21))
    print(f"voie {c} : attendu {f:.1f} Hz, pic à {best[1]:+d} cents, amplitude {best[0]:.0f}")
