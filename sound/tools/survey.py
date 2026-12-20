#!/usr/bin/env python3
"""Look at recordings without listening: length, and loudness through time.

    uv run --with numpy tools/survey.py raw/weather/wind-bsb/0595-wind.wav [more...]
    uv run --with numpy tools/survey.py --peaks raw/seaside/.../x.wav   # loud moments too

For each file: seconds, channels and rate, then the loudness (RMS, dB) of each second
as a strip of digits (0 quiet ... 9 loud, relative to the file's loudest second), the
steadiest stretches for a loop (lowest spread of loudness over 12 s), and with --peaks
the loudest short moments and how sharply they start (for one-off sounds: a wave's
crash, a gull's call, a thunder clap). Also the share of energy above 4 kHz, which says
how much an 11025 Hz copy would lose.
"""
import json
import subprocess
import sys

import numpy as np

RATE = 22050


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=channels,sample_rate:format=duration",
                          "-of", "json", path], capture_output=True, text=True).stdout
    j = json.loads(out)
    st = j["streams"][0] if j.get("streams") else {}
    return float(j["format"].get("duration", 0)), st.get("channels"), st.get("sample_rate")


def load(path, seconds=None):
    cmd = ["ffmpeg", "-v", "error", "-i", path]
    if seconds:
        cmd += ["-t", str(seconds)]
    cmd += ["-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, dtype=np.float32).astype(np.float64)


def main():
    peaks = "--peaks" in sys.argv
    for path in [a for a in sys.argv[1:] if not a.startswith("--")]:
        dur, ch, rate = probe(path)
        x = load(path, 600)
        if len(x) < RATE:
            print(path, "too short or unreadable")
            continue
        n = len(x) // RATE
        sec = x[:n * RATE].reshape(n, RATE)
        rms = 20 * np.log10(np.sqrt((sec ** 2).mean(axis=1)) + 1e-9)
        top = rms.max()
        strip = "".join(str(int(np.clip(9 + (v - top) / 4, 0, 9))) for v in rms)
        spec = np.abs(np.fft.rfft(x[:RATE * min(n, 60)]))
        f = np.fft.rfftfreq(RATE * min(n, 60), 1 / RATE)
        hi = spec[f > 4000].sum() / spec.sum()
        print(f"\n{path}\n  {dur:.1f} s, {ch} ch, {rate} Hz; loudest second {top:.1f} dB; above 4 kHz {hi:.0%}")
        for i in range(0, len(strip), 60):
            print(f"  {i:4d}s {strip[i:i + 60]}")
        w = 12
        if n > w + 2:
            spread = [(rms[i:i + w].std(), i) for i in range(n - w)]
            spread.sort()
            picks = []
            for s, i in spread:
                if all(abs(i - j) >= w for j in picks):
                    picks.append(i)
                if len(picks) == 3:
                    break
            print("  steadiest 12 s from:", ", ".join(f"{i}s (±{rms[i:i + w].std():.1f} dB, {rms[i:i + w].mean():.0f} dB)"
                                                     for i in picks))
        if peaks:
            hop = RATE // 20  # 50 ms
            m = len(x) // hop
            env = np.sqrt((x[:m * hop].reshape(m, hop) ** 2).mean(axis=1)) + 1e-9
            db = 20 * np.log10(env)
            order = np.argsort(db)[::-1]
            chosen = []
            for k in order:
                if all(abs(k - c) > 30 for c in chosen):  # 1.5 s apart
                    chosen.append(k)
                if len(chosen) == 8:
                    break
            out = []
            for k in sorted(chosen):
                before = db[max(0, k - 10):k].min() if k else db[k]
                out.append(f"{k * 0.05:.2f}s {db[k]:.0f}dB (+{db[k] - before:.0f})")
            print("  loud moments:", "; ".join(out))


main()
