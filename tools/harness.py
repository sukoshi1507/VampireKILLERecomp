#!/usr/bin/env python3
"""Frontal libretro sans interface : joue une ROM, capture son, image et registres AY.

usage: harness.py ROM PREFIXE [--frames N] [--press IMAGE:BOUTON:DUREE ...] [--shot IMAGE ...]
Produit PREFIXE.wav, PREFIXE.trace (une ligne par image) et PREFIXE_<image>.ppm
"""
import argparse
import ctypes as C
import os
import wave

CORE = "/usr/lib/libretro/genesis_plus_gx_libretro.so"
BUTTONS = {"b": 0, "a": 1, "start": 3, "up": 4, "down": 5, "left": 6, "right": 7, "c": 8}
AY_SHADOW = 0x808E  # copie des registres AY en RAM de travail ($FF808E)


class GameInfo(C.Structure):
    _fields_ = [("path", C.c_char_p), ("data", C.c_void_p), ("size", C.c_size_t), ("meta", C.c_char_p)]


class Timing(C.Structure):
    _fields_ = [("w", C.c_uint), ("h", C.c_uint), ("mw", C.c_uint), ("mh", C.c_uint),
                ("aspect", C.c_float), ("fps", C.c_double), ("rate", C.c_double)]


ap = argparse.ArgumentParser()
ap.add_argument("rom")
ap.add_argument("prefix")
ap.add_argument("--frames", type=int, default=3000)
ap.add_argument("--press", action="append", default=[])
ap.add_argument("--shot", type=int, action="append", default=[])
ap.add_argument("--poke", action="append", default=[], help="IMAGE:ADRESSE_MSX_HEX:VALEUR")
ap.add_argument("--mdump", action="store_true", help="écrit PREFIXE.msx : la RAM MSX $C000-$FFFF à chaque image")
ap.add_argument("--zdump", action="store_true", help="écrit PREFIXE.zram : la RAM Z80 à chaque image")
args = ap.parse_args()

frame, audio, pixfmt, last = 0, bytearray(), [0], [None]
presses = [(int(f), BUTTONS[b], int(d)) for f, b, d in (p.split(":") for p in args.press)]
sysdir = C.c_char_p(b".")


@C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)
def environment(cmd, data):
    if cmd == 10:  # SET_PIXEL_FORMAT
        pixfmt[0] = C.cast(data, C.POINTER(C.c_int))[0]
        return True
    if cmd in (9, 31):  # dossiers système et sauvegarde
        C.cast(data, C.POINTER(C.c_char_p))[0] = sysdir.value
        return True
    return False


@C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t)
def video(data, w, h, pitch):
    if data:
        last[0] = (C.string_at(data, pitch * h), w, h, pitch)


@C.CFUNCTYPE(None, C.c_int16, C.c_int16)
def sample(left, right):
    pass


@C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t)
def sample_batch(data, n):
    audio.extend(C.string_at(data, n * 4))
    return n


@C.CFUNCTYPE(None)
def poll():
    pass


@C.CFUNCTYPE(C.c_int16, C.c_uint, C.c_uint, C.c_uint, C.c_uint)
def state(port, device, index, button):
    return int(port == 0 and any(b == button and f <= frame < f + d for f, b, d in presses))


core = C.CDLL(CORE)
core.retro_set_environment(environment)
core.retro_init()
core.retro_set_video_refresh(video)
core.retro_set_audio_sample(sample)
core.retro_set_audio_sample_batch(sample_batch)
core.retro_set_input_poll(poll)
core.retro_set_input_state(state)
rom = open(args.rom, "rb").read()
buf = C.create_string_buffer(rom, len(rom))
path = os.path.abspath(args.prefix + ".md")  # le cœur lit le chemin et exige cette extension
with open(path, "wb") as f:
    f.write(rom)
info = GameInfo(path.encode(), C.cast(buf, C.c_void_p), len(rom), None)
core.retro_load_game.restype = C.c_bool
if not core.retro_load_game(C.byref(info)):
    raise SystemExit("ROM refusée par le cœur")
timing = Timing()
core.retro_get_system_av_info(C.byref(timing))
core.retro_get_memory_data.restype = C.c_void_p
ram = core.retro_get_memory_data(2)


def screenshot(path):
    raw, w, h, pitch = last[0]
    out = bytearray()
    for y in range(h):
        row = raw[y * pitch:y * pitch + w * 2]
        for i in range(0, w * 2, 2):
            p = row[i] | row[i + 1] << 8
            out += bytes(((p >> 11) * 255 // 31, (p >> 5 & 63) * 255 // 63, (p & 31) * 255 // 31))
    with open(path, "wb") as f:
        f.write(b"P6 %d %d 255\n" % (w, h) + out)


core.retro_serialize_size.restype = C.c_size_t
core.retro_serialize.argtypes = [C.c_void_p, C.c_size_t]
state_size = core.retro_serialize_size()
snapshot = C.create_string_buffer(state_size)
mdump = open(args.prefix + ".msx", "wb") if args.mdump else None
zdump = open(args.prefix + ".zram", "wb") if args.zdump else None

with open(args.prefix + ".trace", "w") as trace:
    for frame in range(args.frames):
        for f, addr, value in (p.split(":") for p in args.poke):
            if int(f) == frame:
                C.c_uint8.from_address(ram + ((0x9000 + int(addr, 16) - 0xC000) ^ 1)).value = int(value)
        core.retro_run()
        work = C.string_at(ram, 0x10000)  # mots permutés : octet n à l'indice n^1
        regs = bytes(work[(AY_SHADOW + i) ^ 1] for i in range(14))
        trace.write(f"{frame} {regs.hex()}\n")
        if mdump:  # RAM MSX $C000 = $FF9000
            ram_msx = bytearray(work[0x9000:0xD000])
            ram_msx[0::2], ram_msx[1::2] = ram_msx[1::2], ram_msx[0::2]
            mdump.write(ram_msx)
        if zdump:
            core.retro_serialize(snapshot, state_size)
            zdump.write(snapshot.raw[0x10010:0x12010])  # en-tête (16) + RAM 68000
        if frame in args.shot:
            screenshot(f"{args.prefix}_{frame}.ppm")

with wave.open(args.prefix + ".wav", "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(int(round(timing.rate)))
    w.writeframes(bytes(audio))
os.remove(path)
print(f"{args.frames} images, {len(audio) // 4 / timing.rate:.1f} s de son, pixfmt {pixfmt[0]}")
