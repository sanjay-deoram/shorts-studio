"""Synthesize the house SFX kit into assets/sfx/ (original sounds, not the stock pack everyone uses).

Run: .venv/bin/python tools/make_sfx.py
Drop any of your own .wav/.mp3 into assets/sfx/ too; reference them by file name (without extension).
"""
import wave
from pathlib import Path

import numpy as np

SR = 48000
OUT = Path(__file__).resolve().parent.parent / "assets" / "sfx"
rng = np.random.default_rng(7)


def t(sec):
    return np.arange(int(SR * sec)) / SR


def lowpass(x, cutoff):
    """One-pole lowpass; cutoff may be an array (sweep)."""
    cutoff = np.broadcast_to(cutoff, x.shape)
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.zeros_like(x)
    prev = 0.0
    for i in range(len(x)):
        prev = (1 - a[i]) * x[i] + a[i] * prev
        y[i] = prev
    return y


def highpass(x, cutoff):
    return x - lowpass(x, cutoff)


def save(name, x, peak=0.8):
    x = x / (np.max(np.abs(x)) + 1e-9) * peak
    pcm = (x * 32767).astype(np.int16)
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("wrote", name)


def pop():
    tt = t(0.09)
    f = 950 * np.exp(-tt * 38) + 260
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-tt * 55)
    click = rng.normal(size=tt.size) * np.exp(-tt * 900) * 0.4
    return body + click


def click():
    x = np.zeros(int(SR * 0.06))
    for start, amp in ((0, 1.0), (int(SR * 0.012), 0.55)):
        n = int(SR * 0.004)
        burst = rng.normal(size=n) * np.exp(-np.arange(n) / (SR * 0.0008))
        x[start:start + n] += burst * amp
    return highpass(x, 1800)


def whoosh(dur=0.42, f0=300, f1=4500):
    tt = t(dur)
    env = np.sin(np.pi * tt / dur) ** 2.2
    noise = rng.normal(size=tt.size)
    cutoff = f0 + (f1 - f0) * (tt / dur) ** 1.6
    return highpass(lowpass(noise, cutoff), 150) * env


def swoosh_out():
    return whoosh(0.3, 5000, 400)[::-1] * 0.9


def ding():
    tt = t(1.1)
    base = 1318.5  # E6
    parts = [(1, 1.0, 3.2), (2.76, 0.45, 5.5), (5.4, 0.22, 8.0), (8.93, 0.1, 11)]
    x = sum(a * np.sin(2 * np.pi * base * r * tt) * np.exp(-tt * d) for r, a, d in parts)
    return x * (1 - np.exp(-tt * 900))


def shutter():
    x = np.zeros(int(SR * 0.16))
    for start, amp in ((0, 1.0), (int(SR * 0.075), 0.7)):
        n = int(SR * 0.03)
        nn = np.arange(n) / SR
        burst = rng.normal(size=n) * np.exp(-nn * 160) + 0.5 * np.sin(2 * np.pi * 2400 * nn) * np.exp(-nn * 220)
        x[start:start + n] += burst * amp
    return highpass(x, 600)


def tick():
    tt = t(0.03)
    return np.sin(2 * np.pi * 3200 * tt) * np.exp(-tt * 260)


def bubble():
    tt = t(0.12)
    f = 400 + 1400 * (tt / 0.12) ** 0.6
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / 0.12) ** 2


def thud():
    tt = t(0.25)
    f = 120 * np.exp(-tt * 12) + 45
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 18)


def riser(dur=1.7):
    """Suspense build: rising filtered noise + climbing detuned tone + accelerating pulse, hard stop at the end."""
    x = t(dur)
    prog = x / dur
    env = prog ** 2.2
    noise = rng.standard_normal(len(x))
    sweep = lowpass(highpass(noise, 150 + 1200 * prog), 400 + 7000 * prog ** 1.6)
    f = 90 * 2 ** (2.0 * prog)                      # climbs two octaves
    ph = 2 * np.pi * np.cumsum(f) / SR
    tone = sum(np.sin(k * ph * d) / k for k in (1, 2, 3) for d in (1.0, 1.006))
    rate = 3 + 17 * prog ** 1.5                     # pulse speeds up 3 -> 20 Hz
    pulse = 0.55 + 0.45 * np.sin(2 * np.pi * np.cumsum(rate) / SR) ** 2
    y = (0.55 * sweep / (np.max(np.abs(sweep)) + 1e-9) + 0.45 * tone / 4) * pulse * env
    y[-int(SR * 0.012):] *= np.linspace(1, 0, int(SR * 0.012))
    return y


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    save("pop", pop())
    save("click", click(), 0.7)
    save("whoosh", whoosh(), 0.6)
    save("swoosh_out", swoosh_out(), 0.55)
    save("ding", ding(), 0.5)
    save("shutter", shutter(), 0.7)
    save("tick", tick(), 0.5)
    save("bubble", bubble(), 0.6)
    save("thud", thud(), 0.9)
    save("riser", riser(), 0.75)
