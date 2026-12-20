#!/usr/bin/env python3
"""Build the sound bank: the WAV files the Tiny FX plays, from the recordings in raw/.

    uv run --with numpy tools/make_bank.py            # everything in bank.py -> bank/
    uv run --with numpy tools/make_bank.py w_rain1    # just these
    uv run --with numpy tools/make_bank.py --list     # sizes and seconds, from bank/

bank.py lists each sound: where it comes from, the part to use, whether it loops, its
rate (22050, or 11025 for deep sounds, half the space), filters. Each one is cut out
and made mono with ffmpeg, then here: a loop has its end blended into its start so it
repeats without a seam, a one-off gets short fades; beds are brought to one loudness
and one-offs to one peak, so the plugins' gains mean the same for every sound. Then
ffmpeg packs it as IMA ADPCM (4 bits a sample) in 512-byte blocks, the Tiny FX's
format. bank/index.txt (name, size, crc32) is what the Art Matrix copies by, and
bank/CREDITS.txt says where every sound came from.

Copy bank/ to the SD card as /sounds (tools/put_bank.sh, or by hand with a card reader).
"""
import binascii
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "bank")
sys.path.insert(0, ROOT)
import bank as recipe  # noqa: E402

BED_RMS_DB = -20.0  # beds are brought to this loudness
SHOT_PEAK_DB = -3.0  # one-offs to this peak
CEILING = 0.94
BLOCK = 1017  # samples in a 512-byte mono IMA ADPCM block


def db(x):
    return 10 ** (x / 20)


def cut(s, rate, src=None, start=None):
    # the part of the recording, mono float32 at the rate, filtered
    src = os.path.join(ROOT, src or s["src"])
    filters = []
    if s.get("hp"):
        filters.append(f"highpass=f={s['hp']}")
    if s.get("lp"):
        filters.append(f"lowpass=f={s['lp']}")
    if s.get("af"):
        filters.append(s["af"])
    length = s["length"] + (s.get("xfade", 1.5) if s.get("loop") else 0)
    at = s.get("start", 0) if start is None else start
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", str(at), "-t", str(length),
           "-i", src, "-ac", "1", "-ar", str(rate)]
    if filters:
        cmd += ["-af", ",".join(filters)]
    cmd += ["-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def hail(n, rate, per_second, seed):
    # hailstones: short bright ticks at random moments, each its own size
    rng = np.random.default_rng(seed)
    out = np.zeros(n)
    count = int(n / rate * per_second)
    for at in rng.integers(0, n - rate // 20, count):
        k = int(rate * rng.uniform(0.003, 0.012))
        tick = rng.standard_normal(k) * np.exp(-np.linspace(0, 6, k))
        tick -= np.convolve(tick, np.ones(3) / 3, mode="same")  # keep the bright part
        out[at:at + k] += tick * rng.uniform(0.15, 1.0)
    return out


def loop_seamless(x, rate, xfade):
    # play x[xf:], with its last xf samples blended into x[:xf]: the end then flows
    # straight on into the start. Equal-power blend
    xf = int(xfade * rate)
    if len(x) < 3 * xf:
        raise ValueError("too short to loop with that blend")
    t = np.linspace(0, 1, xf)
    fade_in = np.sin(t * np.pi / 2)
    fade_out = np.cos(t * np.pi / 2)
    body = x[xf:].copy()
    body[-xf:] = body[-xf:] * fade_out + x[:xf] * fade_in
    return body


def shape_shot(x, rate, fade_in=0.004, fade_out=0.08):
    n_in = max(1, int(fade_in * rate))
    n_out = max(1, int(fade_out * rate))
    x = x.copy()
    x[:n_in] *= np.linspace(0, 1, n_in)
    x[-n_out:] *= np.linspace(1, 0, n_out)
    return x


def level(x, s):
    if s.get("loop"):
        rms = np.sqrt(np.mean(x ** 2)) + 1e-9
        x = x * db(BED_RMS_DB + s.get("gain_db", 0)) / rms
    else:
        peak = np.max(np.abs(x)) + 1e-9
        x = x * db(SHOT_PEAK_DB + s.get("gain_db", 0)) / peak
    # a soft ceiling rather than clipping
    over = np.abs(x) > CEILING
    if over.any():
        x[over] = np.sign(x[over]) * (CEILING + (1 - CEILING) * np.tanh((np.abs(x[over]) - CEILING) / (1 - CEILING)))
    return x


def write_adpcm(x, rate, path):
    pcm = np.clip(np.round(x * 32767), -32768, 32767).astype("<i2")
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = tmp.name
    try:
        with wave.open(tmp_path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(pcm.tobytes())
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", tmp_path,
                        "-c:a", "adpcm_ima_wav", "-block_size", "512", "-map_metadata", "-1",
                        "-fflags", "+bitexact", "-flags:a", "+bitexact", path], check=True)
    finally:
        os.remove(tmp_path)


def build(s):
    rate = s.get("rate", 22050)
    x = cut(s, rate)
    for src, start, gain in s.get("layers", ()):
        y = cut(s, rate, src, start)
        n = min(len(x), len(y))
        x = x[:n] + y[:n] * db(gain)
    if s.get("hail"):
        rms = np.sqrt(np.mean(x ** 2))
        ticks = hail(len(x), rate, s["hail"], 7)
        x = x + ticks * rms * 2.5 / (np.sqrt(np.mean(ticks ** 2)) + 1e-9)
    if s.get("loop"):
        # a whole number of ADPCM blocks (1017 samples each): a part-filled last block is
        # padded with silence, which would be a gap every time it loops
        xf = int(s.get("xfade", 1.5) * rate)
        x = x[:(len(x) - xf) // BLOCK * BLOCK + xf]
        x = loop_seamless(x, rate, s.get("xfade", 1.5))
    else:
        x = shape_shot(x, rate, s.get("fade_in", 0.004), s.get("fade_out", 0.08))
    x = level(x, s)
    path = os.path.join(OUT, s["name"] + ".wav")
    write_adpcm(x, rate, path)
    return path, len(x) / rate


def write_index():
    lines = []
    for s in recipe.SOUNDS:
        path = os.path.join(OUT, s["name"] + ".wav")
        if not os.path.exists(path):
            continue
        data = open(path, "rb").read()
        lines.append(f"{s['name']} {len(data)} {binascii.crc32(data) & 0xFFFFFFFF}")
    with open(os.path.join(OUT, "index.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    credits = ["Sounds for the Art Matrix Sound Box, and where they came from.", ""]
    for s in recipe.SOUNDS:
        credits.append(f"{s['name']}: {s.get('credit', 'made for this project')}")
    with open(os.path.join(OUT, "CREDITS.txt"), "w") as f:
        f.write("\n".join(credits) + "\n")
    return lines


def main():
    os.makedirs(OUT, exist_ok=True)
    args = sys.argv[1:]
    if args != ["--list"]:
        for s in recipe.SOUNDS:
            if args and s["name"] not in args:
                continue
            path, seconds = build(s)
            print(f"{s['name']:14s} {seconds:5.1f} s  {os.path.getsize(path) / 1024:6.1f} kB"
                  f"  {'loop' if s.get('loop') else 'once'} {s.get('rate', 22050)}")
    lines = write_index()
    total = sum(int(line.split()[1]) for line in lines)
    print(f"{len(lines)} sounds, {total / 1024:.0f} kB in all (the Tiny FX has about 2070 kB free)")


main()
