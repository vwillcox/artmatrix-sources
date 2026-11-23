"""Estimates what a frame costs on the board, from a run on this computer: it times the
plugin's plain Python (everything outside the viper kernels) and counts the kernels'
calls and memory accesses, then scales both with board costs.

    uv run --with pillow --with numpy python tools/profile.py [seconds] [battle] [skill] [palette]
    uv run --with pillow --with numpy python tools/profile.py vortex [seconds] [level]

Board costs (see README): a viper array access about 0.14 us (RetroRail's measured
128x128 palette loop: 7 ms for about 3 accesses a pixel), a call from Python into a
kernel about 8 us, and plain Python PY_FACTOR times slower than CPython here, which
'vortex' mode works out from Vortex's measured 15 ms a frame on its level 20.
"""
import gc
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import mock  # noqa: E402

ACCESS_US = 0.14
CALL_US = 8.0
PY_FACTOR = 120.0  # fitted by 'vortex' mode on 2026-11-23 (119 and 125); see the README

counts = {"access": 0}


class Counted:
    # a memoryview that counts every read and write
    __slots__ = ("m",)

    def __init__(self, m):
        self.m = m

    def __getitem__(self, i):
        counts["access"] += 1
        return self.m[i]

    def __setitem__(self, i, v):
        counts["access"] += 1
        self.m[i] = v

    def __len__(self):
        return len(self.m)


def counting_viper(fn):
    hints = fn.__annotations__

    def wrapped(*args):
        out = []
        for name, value in zip(fn.__code__.co_varnames, args):
            if hints.get(name) == "ptr32":
                if isinstance(value, mock.Picture):
                    value = memoryview(value.buf).cast("i")
                elif not (isinstance(value, memoryview) and value.format == "i"):
                    value = memoryview(value).cast("B").cast("i")
                value = Counted(value)
            out.append(value)
        return fn(*out)
    wrapped.__name__ = fn.__name__
    return wrapped


mock.micropython.viper = counting_viper

vortex = len(sys.argv) > 1 and sys.argv[1] == "vortex"
args = sys.argv[2:] if vortex else sys.argv[1:]
seconds = float(args[0]) if len(args) > 0 else 30
start = int(args[1]) if len(args) > 1 else (20 if vortex else 1)
if not vortex:
    mock.SETTINGS["skill"] = args[2] if len(args) > 2 else "expert"
    mock.SETTINGS["palette"] = args[3] if len(args) > 3 else "shifting"
else:
    mock.SETTINGS["skill"] = "expert"
kernel = {"t": 0.0, "calls": 0}
wrapped_vec = False


def wrap_kernels(v):
    for name in dir(v):
        fn = getattr(v, name)
        if callable(fn) and getattr(fn, "__name__", "") == name and name not in ("ink", "frame", "array"):
            def timed(*a, _fn=fn):
                t0 = time.perf_counter()
                r = _fn(*a)
                kernel["t"] += time.perf_counter() - t0
                kernel["calls"] += 1
                return r
            setattr(v, name, timed)


def run_once():
    global plugin
    for k in [k for k in sys.modules if "ridgeline" in k or "vortex" in k]:
        del sys.modules[k]
    random.seed(2)
    if vortex:
        plugin = __import__(str(Path.home() / "Projects" / "artmatrix-vortex" / "vortex"))
        plugin.SAVE = "/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad/vortex_prof.json"
    else:
        plugin = __import__(str(ROOT / "ridgeline"))
        plugin.SAVE = "/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad/ridgeline_prof.json"
    wrapped_vec = False
    rows = []
    started = False
    gc.disable()  # CPython's collector would add spikes the board's doesn't have
    for i in range(int(seconds * 30)):
        if i % 60 == 0:
            gc.collect()
        mock.clock["ms"] += 33
        if not wrapped_vec and plugin.parts.get("vec") is not None:
            wrap_kernels(plugin.parts["vec"])
            wrapped_vec = True
        counts["access"] = 0
        kernel["t"] = 0.0
        kernel["calls"] = 0
        t0 = time.perf_counter()
        plugin.update()
        total = time.perf_counter() - t0
        g = plugin.game
        if g is None or not wrapped_vec:
            continue
        if not started:
            if vortex:
                g.start_level(start)
            elif start > 1:
                g.start_battle(start)
            started = True
            continue
        py = total - kernel["t"]
        est = py * 1e3 * PY_FACTOR + counts["access"] * ACCESS_US / 1e3 + kernel["calls"] * CALL_US / 1e3
        state = (g.level if vortex else g.battle)
        rows.append((est, py * 1e3, counts["access"], kernel["calls"], state, getattr(g, "state", 0), i))
    gc.enable()
    return rows


# the same frames three times (the run is repeatable): each frame's quickest time, so
# this computer's own hiccups don't count
runs = [run_once() for _ in range(3)]
rows = []
differ = 0
for frames in zip(*runs):
    best = min(frames, key=lambda r: r[1])
    rows.append(best)
    differ += len(set(r[2] for r in frames)) > 1
if differ:
    print("note: %d frames differed between the runs" % differ)
rows.sort()
n = len(rows)
mean = sum(r[0] for r in rows) / n
py_mean = sum(r[1] for r in rows) / n
acc_mean = sum(r[2] for r in rows) / n
calls_mean = sum(r[3] for r in rows) / n
print("%d frames: python %.3f ms here (x%.0f = %.1f ms), %.0f accesses (%.1f ms), %.0f kernel calls (%.1f ms)" % (
    n, py_mean, PY_FACTOR, py_mean * PY_FACTOR, acc_mean, acc_mean * ACCESS_US / 1e3, calls_mean,
    calls_mean * CALL_US / 1e3))
print("estimated board frame: mean %.1f ms, 90%% %.1f ms, worst %.1f ms" % (mean, rows[int(n * 0.9)][0], rows[-1][0]))
w = rows[-1]
print("worst frame: python %.3f ms here, %d accesses, %d calls, at %s %d" % (
    w[1], w[2], w[3], "level" if vortex else "battle", w[4]))
print("heaviest:", " ".join("%.0fms/%dacc/state%d/f%d" % (r[0], r[2], r[5], r[6]) for r in rows[-6:]))
if vortex:
    # what PY_FACTOR makes Vortex's mean come out at its measured 15 ms
    rest = acc_mean * ACCESS_US / 1e3 + calls_mean * CALL_US / 1e3
    print("PY_FACTOR that fits Vortex's 15 ms: %.0f" % ((15.0 - rest) / py_mean))
