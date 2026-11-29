"""Build a menu of click / pop / shutter variations to choose from.

Run: .venv/bin/python tools/sfx_variants.py
Writes assets/sfx/variants/<NN>_<name>.wav plus _menu.m4a: a voice says the number, then the sound plays twice.
Reference a chosen one in edit.json as "variants/07_pen_click".
"""
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

SR = 48000
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "sfx" / "variants"
rng = np.random.default_rng(11)


def t(sec):
    return np.arange(int(SR * sec)) / SR


def onepole(x, cutoff):
    a = np.exp(-2 * np.pi * np.broadcast_to(cutoff, x.shape) / SR)
    y = np.empty_like(x)
    p = 0.0
    for i in range(len(x)):
        p = (1 - a[i]) * x[i] + a[i] * p
        y[i] = p
    return y


def hp(x, c):
    return x - onepole(x, c)


def bp(x, lo, hi):
    return onepole(hp(x, lo), hi)


def burst(dur, decay, lo=1000, hi=9000):
    n = rng.normal(size=int(SR * dur)) * np.exp(-t(dur) * decay)
    return bp(n, lo, hi)


def tone(f0, f1, dur, decay, kind="sin"):
    tt = t(dur)
    f = f1 + (f0 - f1) * np.exp(-tt * 40) if f0 != f1 else np.full_like(tt, f0)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-tt * decay)


def place(*parts, length=None):
    """parts = (offset_sec, signal, gain)"""
    end = max(int(o * SR) + len(s) for o, s, _ in parts)
    y = np.zeros(length or end)
    for o, s, g in parts:
        i = int(o * SR)
        y[i:i + len(s)] += s[: len(y) - i] * g
    return y


def resonate(x, freq, q_decay):
    tt = t(0.08)
    ir = np.sin(2 * np.pi * freq * tt) * np.exp(-tt * q_decay)
    return np.convolve(x, ir)[: len(x) + len(ir) // 2]


S = {}
# ---- clicks
S["mouse_click"] = place((0, burst(0.006, 900, 1800, 9000), 1), (0.011, burst(0.005, 900, 1800, 9000), 0.5))
S["trackpad_tap"] = onepole(burst(0.012, 500, 300, 3000), 2500) * 1.0
S["mech_keyboard"] = place((0, resonate(burst(0.004, 1200, 500, 6000), 1900, 140), 1),
                           (0.018, resonate(burst(0.004, 1200, 500, 6000), 1300, 160), 0.6))
S["pen_click"] = place((0, resonate(burst(0.003, 1500, 2000, 12000), 4200, 300), 1),
                       (0.055, resonate(burst(0.003, 1500, 2000, 12000), 3600, 300), 0.8))
S["ui_tick"] = tone(3600, 3600, 0.03, 220)
S["wood_click"] = resonate(burst(0.003, 2000, 300, 5000), 950, 90)
S["switch_toggle"] = place((0, resonate(burst(0.004, 1200, 800, 7000), 2600, 180), 1),
                           (0.03, tone(1400, 1400, 0.04, 120), 0.25))
S["soft_click_low"] = resonate(burst(0.006, 700, 150, 1800), 520, 70)
# ---- pops
S["bubble_pop"] = place((0, tone(500, 1700, 0.09, 30) * np.sin(np.pi * t(0.09) / 0.09) ** 2, 1))
S["mouth_pop"] = place((0, tone(900, 180, 0.12, 35), 1), (0, burst(0.004, 1500, 500, 6000), 0.3))
S["cork_pop"] = place((0, burst(0.01, 300, 200, 4000), 1), (0.004, tone(700, 260, 0.1, 45), 0.8))
S["soft_pop"] = tone(600, 300, 0.08, 60)
S["high_pop"] = place((0, tone(1800, 900, 0.06, 70), 1), (0, burst(0.003, 2000, 2000, 10000), 0.3))
S["pop_snap"] = place((0, burst(0.004, 1400, 1500, 11000), 1), (0.002, tone(1200, 500, 0.05, 90), 0.6))
S["ui_blip_up"] = tone(700, 700, 0.07, 45) * 0 + np.sin(2 * np.pi * np.cumsum(700 + 900 * t(0.07) / 0.07) / SR) * np.exp(-t(0.07) * 30)
# ---- shutters
S["iphone_shutter"] = place((0, burst(0.012, 400, 1500, 9000), 1), (0.045, burst(0.016, 300, 1200, 8000), 0.8))
S["dslr_shutter"] = place((0, resonate(burst(0.02, 200, 400, 7000), 1800, 90), 1),
                          (0.07, resonate(burst(0.025, 160, 300, 6000), 1300, 80), 0.9))
S["film_camera"] = place((0, burst(0.02, 250, 600, 8000), 1),
                         (0.09, resonate(burst(0.015, 300, 400, 6000), 2200, 120), 0.7),
                         (0.16, onepole(rng.normal(size=int(SR * 0.25)) * np.sin(np.pi * t(0.25) / 0.25), 1500), 0.25))
S["screenshot_snap"] = place((0, burst(0.006, 900, 2500, 12000), 1), (0.025, tone(2400, 1200, 0.05, 80), 0.3))


def save(path, x, peak=0.85):
    x = x / (np.max(np.abs(x)) + 1e-9) * peak
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    menu = []
    for k, (name, sig) in enumerate(S.items(), 1):
        f = OUT / f"{k:02d}_{name}.wav"
        save(f, sig)
        v = tmp / f"say{k}.aiff"
        subprocess.run(["say", "-v", "Samantha", "-o", str(v), str(k)], check=True)
        menu += [v, f, f]
        print(f.name)
    # concat: number, 0.3s, sound, 0.5s, sound, 0.9s
    inputs, fc = [], []
    for i, p in enumerate(menu):
        inputs += ["-i", str(p)]
        pad = 0.3 if i % 3 == 0 else (0.5 if i % 3 == 1 else 0.9)
        fc.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=mono,apad=pad_dur={pad}[a{i}]")
    fc.append("".join(f"[a{i}]" for i in range(len(menu))) + f"concat=n={len(menu)}:v=0:a=1[out]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", "[out]",
                    "-c:a", "aac", "-b:a", "192k", str(OUT / "_menu.m4a")], check=True)
    print("menu ->", OUT / "_menu.m4a")
