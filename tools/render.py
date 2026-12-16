"""Render a short from projects/<name>/edit.json.

  .venv/bin/python tools/render.py <name>              # full quality -> edit.json "output"
  .venv/bin/python tools/render.py <name> --preview    # fast 540x960 -> projects/<name>/renders/preview.mp4 + contact sheet

Timing anchors (texts / overlays / sfx) can use either:
  "at_word": <word index>   (start of that spoken word, survives re-cuts)  /  "until_word": <idx> (end of that word)
  "start": <sec>, "end": <sec> or "duration": <sec>   (seconds in the FINAL edited timeline)
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 1920, 30
SFX_DIR = ROOT / "assets" / "sfx"
MUSIC_DIR = ROOT / "assets" / "music"

CAPTION_STYLE = {
    "font": "TikTok Sans Caption",
    "size": 80,
    "color": "#FFFFFF",
    "outline_color": "#000000",
    "outline": 5,
    "shadow": 2,
    "y": 1280,            # caption center; 2/3 down = bottom third, above TikTok/Reels UI
    "emphasis_font": "Instrument Serif",
    "emphasis_color": "#F5D90A",
    "emphasis_scale": 1.25,
}


# ---------------------------------------------------------------- helpers
def ass_color(hex_, alpha=0):
    h = hex_.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H{alpha:02X}{b}{g}{r}".upper()


def ass_time(t):
    t = max(0, t)
    cs = int(round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), None)
    has_audio = any(s["codec_type"] == "audio" for s in j["streams"])
    dur = float(j["format"].get("duration", 0) or 0)
    return (v["width"], v["height"]) if v else (0, 0), dur, has_audio


def find_asset(name, folder):
    p = Path(name)
    if p.is_absolute() and p.exists():
        return p
    for cand in [folder / name] + [folder / f"{name}{ext}" for ext in (".wav", ".mp3", ".m4a", ".aiff")]:
        if cand.exists():
            return cand
    raise FileNotFoundError(f"asset not found: {name} in {folder}")


def loudness_env(src, sr=8000, win=0.05):
    """(window seconds, dB RMS per window) of the source audio, for dropping speechless pieces."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                         capture_output=True).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    n = int(sr * win)
    a = a[: len(a) // n * n].reshape(-1, n)
    return win, 20 * np.log10(np.sqrt((a ** 2).mean(axis=1)) + 1e-9)


def detect_breaths(src, c):
    """[[start, end], ...] of in-breaths: unvoiced, quieter than speech, mid-band hiss (1.2-3.8 kHz).
    Fricatives (s, f, sh) are also unvoiced but sit higher (> 4 kHz), so the centroid band keeps them."""
    import numpy as np
    sr, hop, win = 16000, 320, 640
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                         capture_output=True).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    n = (len(a) - win) // hop
    fr = np.lib.stride_tricks.sliding_window_view(a, win)[::hop][:n]
    rms = 20 * np.log10(np.sqrt((fr ** 2).mean(axis=1)) + 1e-9)
    P = np.abs(np.fft.rfft(fr * np.hanning(win), axis=1)) ** 2 + 1e-12
    f = np.fft.rfftfreq(win, 1 / sr)
    cen = (P * f).sum(axis=1) / P.sum(axis=1)
    y = fr - fr.mean(axis=1, keepdims=True)
    ac = np.fft.irfft(np.abs(np.fft.rfft(y, 2 * win, axis=1)) ** 2, axis=1)[:, :win]
    voi = ac[:, sr // 400: sr // 70].max(axis=1) / (ac[:, 0] + 1e-12)
    lo, hi = c.get("breath_db", [-42, -24])
    is_b = (rms > lo) & (rms < hi) & (voi < 0.35) & (cen > 1200) & (cen < 3800)
    out, i, t = [], 0, hop / sr
    while i < n:
        if is_b[i]:
            j = i
            while j < n and (is_b[j] or (j + 1 < n and is_b[j + 1])):   # bridge 1-frame dropouts
                j += 1
            if (j - i) * t >= c.get("breath_min", 0.15):
                out.append([i * t + 0.01, j * t + win / sr - 0.02])
            i = j
        else:
            i += 1
    return out


def detect_silences(src, db, min_dur):
    """[[start, end], ...] of real silences in the source audio."""
    r = subprocess.run(["ffmpeg", "-nostats", "-i", str(src), "-af", f"silencedetect=noise={db}dB:d={min_dur}",
                        "-f", "null", "-"], capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return [[s, e] for s, e in zip(starts, ends)]


def detect_silences_rms(src, db, min_dur, win=0.02):
    """Like detect_silences, but on 20 ms RMS loudness instead of sample peaks, so room-noise spikes
    don't break a pause into pieces too short to cut (cuts.silence_mode = "rms")."""
    w, env = loudness_env(src, win=win)
    out, run = [], None
    for i, v in enumerate(list(env) + [0.0]):
        if v < db and run is None:
            run = i
        elif v >= db and run is not None:
            if (i - run) * w >= min_dur:
                out.append([run * w, i * w])
            run = None
    return out


def find_silences(src, c):
    """Silences to cut, per the edit's cuts settings (peak-based ffmpeg silencedetect, or RMS)."""
    if not c.get("cut_silences", True):
        return []
    fn = detect_silences_rms if c.get("silence_mode") == "rms" else detect_silences
    return fn(src, c.get("silence_db", -35), c.get("silence_min", c["max_gap"]))


CLEAN_RE =re.compile(r"[^\w'’\s?!]")


def clean_word(w):
    w = re.sub(r"(?<=\w)-(?=\w)", " ", w)   # de-influence -> de influence
    w = CLEAN_RE.sub("", w)                 # drop . , - — : ; " etc.
    w = w.replace("?", "").replace("!", "")
    return w.strip()


# ---------------------------------------------------------------- timeline
class Timeline:
    def __init__(self, edit, words, src_dur, silences=(), env=None):
        self.words = words
        c = edit["cuts"]
        removed = set()
        for a, b in c.get("remove_words", []):
            removed.update(range(a, b + 1))
        self.removed = removed
        kept = [w for w in words if w["i"] not in removed]
        segs = []
        for w in kept:
            s, e = w["start"] - c["pad_before"], w["end"] + c["pad_after"]
            if (segs and w["start"] - segs[-1]["last_end"] <= c["max_gap"]
                    and self._removed_between(segs[-1]["last_i"], w["i"]) == 0):
                segs[-1]["e"] = max(segs[-1]["e"], e)
                segs[-1]["last_end"] = w["end"]
                segs[-1]["last_i"] = w["i"]
            else:
                segs.append({"s": s, "e": e, "last_end": w["end"], "last_i": w["i"]})
        keep = []
        for sg in segs:
            s, e = max(0.0, sg["s"]), min(src_dur, sg["e"])
            if keep and s < keep[-1][1]:
                s = keep[-1][1]
            if e - s > 0.04:
                keep.append([s, e])
        # explicit time removals + real audio silences (Whisper often stretches a word over a pause)
        removals = list(c.get("remove_times", []))
        keep_t = c.get("keep_times", [])
        for a, b in silences:
            a2, b2 = a + c["pad_after"], b - c["pad_before"]
            if b2 - a2 > 0.05 and not any(ka < b2 and kb > a2 for ka, kb in keep_t):
                removals.append([a2, b2])
        for a, b in removals:
            nk = []
            for s, e in keep:
                if b <= s or a >= e:
                    nk.append([s, e])
                else:
                    if a > s:
                        nk.append([s, a])
                    if b < e:
                        nk.append([b, e])
            keep = [k for k in nk if k[1] - k[0] > 0.04]
        # silence_mode "rms": Whisper often ends a word before its tail fades ("screens" -> "screen").
        # Let each piece run on until the audio really drops below silence_db (max 0.25 s, never into the next piece).
        if env is not None and c.get("silence_mode") == "rms":
            win, db = env
            thr = float(c.get("silence_db", -35))
            for k in range(len(keep)):
                lim = min(keep[k][1] + 0.25, keep[k + 1][0] if k + 1 < len(keep) else src_dur)
                t = keep[k][1]
                while t + win <= lim and int(t / win) < len(db) and db[int(t / win)] >= thr:
                    t += win
                keep[k][1] = t
        # cuts.drop_quiet: drop leftover pieces with no speech in them (room-tone blips between silences)
        if env is not None and c.get("drop_quiet"):
            win, db = env
            floor = float(c.get("drop_quiet_db", -25))
            keep = [[s, e] for s, e in keep
                    if db[int(s / win): max(int(s / win) + 1, int(e / win))].max() > floor]
        self.keep = keep
        # cuts.overlap: each segment's audio crossfades into the previous one's tail (J-cut feel, no dead air).
        # Video stays a hard cut: segment k's picture starts `ov` in, so audio and video stay in sync.
        ov = float(c.get("overlap", 0))
        self.ov = [0.0] + [min(ov, (keep[k - 1][1] - keep[k - 1][0]) / 2, (keep[k][1] - keep[k][0]) / 2)
                           for k in range(1, len(keep))]
        self.offsets = []
        acc = 0.0
        for (s, e), o in zip(keep, self.ov):
            acc -= o
            self.offsets.append(acc)
            acc += e - s
        self.duration = acc

    def _removed_between(self, a, b):
        return sum(1 for i in range(a + 1, b) if i in self.removed)

    def map(self, t):
        """source time -> output time (None if cut)."""
        for (s, e), off in zip(self.keep, self.offsets):
            if s <= t <= e:
                return off + t - s
        return None

    def map_near(self, t):
        best = None
        for (s, e), off in zip(self.keep, self.offsets):
            if t < s:
                return off if best is None else best
            best = off + min(t, e) - s
        return best if best is not None else 0.0

    def word_out(self, i):
        w = self.words[i]
        return self.map_near(w["start"]), self.map_near(w["end"])

    def resolve(self, item, default_dur=1.5):
        if "at_word" in item:
            start = self.word_out(item["at_word"])[0] + item.get("offset", 0)
        else:
            start = float(item.get("start", 0))
        if "until_word" in item:
            end = self.word_out(item["until_word"])[1] + item.get("end_offset", 0)
        elif "end" in item:
            end = float(item["end"])
        else:
            end = start + float(item.get("duration", default_dur))
        return start, min(end, self.duration)


# ---------------------------------------------------------------- transparent clips (tip chips, pop-ups)
def add_clips(edit, tl, pdir, cur, inputs, fc, n_in):
    """`clips`: transparent .mov overlays (e.g. tools/tip_chip.py), placed by their top-left `x`, `y` and timed with
    at_word/offset. With until_word / end / duration the last frame is held until then and cut; otherwise the
    clip plays once. Returns (label, n_in)."""
    for k, cl in enumerate(edit.get("clips", [])):
        f = Path(cl["file"])
        f = f if f.is_absolute() else pdir / f
        st, en = tl.resolve(cl, default_dur=0)
        inputs += ["-i", str(f)]
        chain = f"[{n_in}:v]fps={FPS},format=rgba"
        if en > st:
            chain += f",tpad=stop_mode=clone:stop_duration={en - st + 1:.2f},trim=duration={en - st:.3f}"
        fc.append(chain + f",setpts=PTS-STARTPTS+{st:.3f}/TB[cl{k}]")
        fc.append(f"[{cur}][cl{k}]overlay={cl.get('x', 0)}:{cl.get('y', 0)}:eof_action=pass[clo{k}]")
        cur, n_in = f"clo{k}", n_in + 1
    return cur, n_in


# ---------------------------------------------------------------- captions (ASS)
def build_ass(edit, tl, path):
    cs = dict(CAPTION_STYLE, **edit.get("caption_style", {}))
    cap = edit["captions"]
    over = {int(k): v for k, v in cap.get("overrides", {}).items()}
    emph = set(cap.get("emphasis", []))
    hide = [tl.resolve(h) if isinstance(h, dict) else tuple(h) for h in cap.get("hide", [])]
    lines = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0",
        "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        # "box": a solid block behind each caption (BorderStyle 3, padded by box_pad) instead of an outline
        (f"Style: Cap,{cs['font']},{cs['size']},{ass_color(cs['color'])},&H000000FF,{ass_color(cs['box'])},"
         f"{ass_color(cs['box'])},0,0,0,0,100,100,{cs.get('spacing', 0)},0,3,{cs.get('box_pad', 16)},0,5,70,70,0,1"
         if cs.get("box") else
         f"Style: Cap,{cs['font']},{cs['size']},{ass_color(cs['color'])},&H000000FF,{ass_color(cs['outline_color'])},"
         f"&H96000000,0,0,0,0,100,100,0,0,1,{cs['outline']},{cs['shadow']},5,70,70,0,1"),
        f"Style: Txt,{cs['font']},{cs['size']},&H00FFFFFF,&H000000FF,&H00000000,&H96000000,0,0,0,0,100,100,0,0,1,4,0,5,40,40,0,1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    if cap.get("enabled", True):
        kept = []
        for w in tl.words:
            if w["i"] in tl.removed:
                continue
            ms = tl.map(w["start"] + 0.01)
            if ms is None:
                continue
            me = tl.map(w["end"]) or tl.map_near(w["end"])
            txt = over.get(w["i"], clean_word(w["w"]))
            if not txt:
                continue
            if cap.get("case") == "lower":
                txt = txt if re.fullmatch(r"I('.*)?", txt) else txt.lower()
            elif cap.get("case") == "upper":
                txt = txt.upper()
            kept.append({"i": w["i"], "t": txt, "s": ms, "e": me, "raw": w["w"]})
        chunks, cur = [], []
        for k, w in enumerate(kept):
            if cur and (len(cur) >= cap.get("max_words", 3) or w["s"] - cur[-1]["e"] > 0.5):
                chunks.append(cur)
                cur = []
            cur.append(w)
            if re.search(r"[.?!,;:]$", w["raw"]):   # natural phrase break
                chunks.append(cur)
                cur = []
        if cur:
            chunks.append(cur)
        for n, ch in enumerate(chunks):
            s = ch[0]["s"]
            e = ch[-1]["e"] + 0.15
            if n + 1 < len(chunks) and chunks[n + 1][0]["s"] - ch[-1]["e"] < 0.6:
                e = chunks[n + 1][0]["s"]
            if any(a <= s < b for a, b in hide):
                continue
            parts = []
            for w in ch:
                if w["i"] in emph:
                    parts.append(f"{{\\fn{cs['emphasis_font']}\\i1\\bord3\\c{ass_color(cs['emphasis_color'])}"
                                 f"\\fs{int(cs['size'] * cs['emphasis_scale'])}}}{w['t']}{{\\r}}")
                else:
                    parts.append(w["t"])
            lines.append(f"Dialogue: 1,{ass_time(s)},{ass_time(e)},Cap,,0,0,0,,{{\\pos(540,{cs['y']})}}{' '.join(parts)}")

    # free text (intro words, labels, keyword hits)
    for tx in edit.get("texts", []):
        s, e = tl.resolve(tx)
        tags = [f"\\pos({tx.get('x', 540)},{tx.get('y', 700)})", f"\\an{tx.get('align', 5)}"]
        if "font" in tx:
            tags.append(f"\\fn{tx['font']}")
        tags.append(f"\\fs{tx.get('size', 90)}")
        tags.append(f"\\c{ass_color(tx.get('color', '#FFFFFF'))}")
        tags.append(f"\\3c{ass_color(tx.get('outline_color', '#000000'))}")
        tags.append(f"\\bord{tx.get('outline', 0)}")
        tags.append(f"\\shad{tx.get('shadow', 0)}")
        if tx.get("italic"):
            tags.append("\\i1")
        if tx.get("rotate"):
            tags.append(f"\\frz{tx['rotate']}")
        if tx.get("anim") == "pop":          # subtle 80ms settle; default is a hard cut
            tags.append("\\fscx85\\fscy85\\t(0,80,\\fscx100\\fscy100)")
        text = tx["text"].replace("\n", "\\N")
        lines.append(f"Dialogue: 2,{ass_time(s)},{ass_time(e)},Txt,,0,0,0,,{{{''.join(tags)}}}{text}")

    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- overlay assets
def rounded_mask(w, h, r, path):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=255)
    m.save(path)


def shadow_png(w, h, r, path, blur=28, opacity=110):
    pad = blur * 3
    im = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([pad, pad + 10, pad + w, pad + h + 10], radius=r, fill=(0, 0, 0, opacity))
    im.filter(ImageFilter.GaussianBlur(blur)).save(path)
    return pad


# ---------------------------------------------------------------- main render
def render(name, preview=False):
    pdir = ROOT / "projects" / name
    edit = json.load(open(pdir / "edit.json"))
    words = json.load(open(pdir / edit.get("words", "words.json")))["words"]
    src = Path(edit["source"])
    src = src if src.is_absolute() else ROOT / src
    (sw, sh), src_dur, _ = probe(src)
    c = edit["cuts"]
    sil = find_silences(src, c)
    if c.get("cut_breaths"):
        sil = sil + [[a - c["pad_after"], b + c["pad_before"]] for a, b in detect_breaths(src, c)]
    tl = Timeline(edit, words, src_dur, sil, loudness_env(src) if (c.get("drop_quiet") or c.get("silence_mode") == "rms") else None)
    build = pdir / "build"
    build.mkdir(exist_ok=True)
    fonts_link = build / "fonts"
    if not fonts_link.exists():
        os.symlink(ROOT / "assets" / "fonts", fonts_link)
    build_ass(edit, tl, build / "captions.ass")

    inputs = ["-i", str(src)]
    n_in = 1
    fc = []
    # 1) cut + concat source
    vparts, aparts = [], []
    for k, (s, e) in enumerate(tl.keep):
        fc.append(f"[0:v]trim={s + tl.ov[k]:.3f}:{e:.3f},setpts=PTS-STARTPTS[v{k}]")
        d = e - s
        fc.append(f"[0:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.012,"
                  f"afade=t=out:st={max(0, d - 0.012):.3f}:d=0.012[a{k}]")
        vparts.append(f"[v{k}]")
        aparts.append(f"[a{k}]")
    fc.append(f"{''.join(vparts)}concat=n={len(tl.keep)}:v=1:a=0[cv]")
    if any(tl.ov):
        prev = aparts[0]
        for k in range(1, len(aparts)):
            out = "[voice]" if k == len(aparts) - 1 else f"[ax{k}]"
            if tl.ov[k] > 0.005:
                fc.append(f"{prev}{aparts[k]}acrossfade=d={tl.ov[k]:.3f}:c1=tri:c2=tri{out}")
            else:
                fc.append(f"{prev}{aparts[k]}concat=n=2:v=0:a=1{out}")
            prev = out
    else:
        fc.append(f"{''.join(aparts)}concat=n={len(tl.keep)}:v=0:a=1[voice]")
    fc.append(f"[cv]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},format=yuv420p[base]")
    cur = "base"

    audio_ins = []  # (label, start_sec, volume)
    sfx_items = list(edit.get("sfx", []))

    # 2) overlays (popups)
    for n, ov in enumerate(edit.get("overlays", [])):
        f = Path(ov["file"])
        if not f.is_absolute():
            f = pdir / f
        start, end = tl.resolve(ov, default_dur=2.5)
        dur = end - start
        (ow, oh), odur, ohas_a = probe(f)
        is_img = f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")
        tw = int(ov.get("w", 920)) // 2 * 2
        th = int(round(tw * oh / ow)) // 2 * 2
        if "max_h" in ov and th > ov["max_h"]:
            th = int(ov["max_h"]) // 2 * 2
            tw = int(round(th * ow / oh)) // 2 * 2
        cx, cy = ov.get("x", 540), ov.get("y", 820)
        x, y = cx - tw // 2, cy - th // 2
        r = int(ov.get("radius", 34))

        if ov.get("bg") in ("black", "dim"):
            alpha = "1" if ov["bg"] == "black" else "0.55"
            fc.append(f"[{cur}]drawbox=x=0:y=0:w=iw:h=ih:color=black@{alpha}:t=fill:"
                      f"enable='between(t,{start:.3f},{end:.3f})'[bg{n}]")
            cur = f"bg{n}"

        if ov.get("shadow", True) and r >= 0:
            sp = build / f"shadow{n}.png"
            pad = shadow_png(tw, th, r, sp)
            inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{end + 0.1:.3f}", "-i", str(sp)]
            fc.append(f"[{n_in}:v]format=rgba[sh{n}]")
            fc.append(f"[{cur}][sh{n}]overlay={x - pad}:{y - pad}:enable='between(t,{start:.3f},{end:.3f})'[s{n}]")
            cur = f"s{n}"
            n_in += 1

        if is_img:
            inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur + 0.1:.3f}", "-i", str(f)]
        else:
            inputs += ["-ss", f"{ov.get('media_start', 0):.3f}", "-i", str(f)]
        mi = n_in
        n_in += 1
        mp = build / f"mask{n}.png"
        rounded_mask(tw, th, max(r, 0), mp)
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur + 0.1:.3f}", "-i", str(mp)]
        ki = n_in
        n_in += 1
        speed = ov.get("speed", 1.0)
        chain = f"[{mi}:v]fps={FPS},setpts=(PTS-STARTPTS)/{speed},scale={tw}:{th}:flags=lanczos,format=rgba"
        if not is_img:
            chain += f",tpad=stop_mode=clone:stop_duration={dur + 1:.2f},trim=duration={dur:.3f}"
        chain += f"[m{n}]"
        fc.append(chain)
        fc.append(f"[{ki}:v]format=gray,scale={tw}:{th}[k{n}]")
        fc.append(f"[m{n}][k{n}]alphamerge,setpts=PTS+{start:.3f}/TB[o{n}]")
        fc.append(f"[{cur}][o{n}]overlay={x}:{y}:eof_action=pass:enable='between(t,{start:.3f},{end:.3f})'[ov{n}]")
        cur = f"ov{n}"

        if ov.get("label"):
            edit.setdefault("texts", []).append({
                "text": ov["label"], "start": start, "end": end, "x": cx, "y": y - 70,
                "size": ov.get("label_size", 72), "outline": 5, "font": CAPTION_STYLE["font"]})
        if ov.get("audio_vol", 0) > 0 and ohas_a and not is_img:
            audio_ins.append(("ovaudio", n, mi, start, ov["audio_vol"], dur))
        if ov.get("sfx"):
            sfx_items.append({"name": ov["sfx"], "start": start, "vol": ov.get("sfx_vol", 1.0)})
        if ov.get("sfx_out"):
            sfx_items.append({"name": ov["sfx_out"], "start": max(0, end - 0.12), "vol": ov.get("sfx_vol", 1.0)})

    cur, n_in = add_clips(edit, tl, pdir, cur, inputs, fc, n_in)
    # re-write captions if overlay labels added texts
    build_ass(edit, tl, build / "captions.ass")
    final_v = "vout"
    scale = ",scale=540:960" if preview else ""
    fc.append(f"[{cur}]ass=captions.ass:fontsdir=fonts{scale}[{final_v}]")

    # 3) audio: voice + sfx + overlay audio + music
    amix = ["[voicefx]"]
    vf = edit.get("voice_fx", True)
    fc.append("[voice]highpass=f=75,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120:makeup=2[voicefx]"
              if vf else "[voice]anull[voicefx]")
    for k, it in enumerate(sfx_items):
        st = tl.resolve(it)[0] if ("at_word" in it or "start" in it) else 0
        p = find_asset(it.get("file") or it["name"], SFX_DIR)
        inputs += ["-i", str(p)]
        ms = int(round(st * 1000))
        fc.append(f"[{n_in}:a]aresample=48000,aformat=channel_layouts=stereo,volume={it.get('vol', 1.0)},"
                  f"adelay={ms}|{ms}[fx{k}]")
        amix.append(f"[fx{k}]")
        n_in += 1
    for kind, n, mi, st, vol, dur in audio_ins:
        ms = int(round(st * 1000))
        fc.append(f"[{mi}:a]atrim=0:{dur:.3f},aresample=48000,aformat=channel_layouts=stereo,volume={vol},"
                  f"adelay={ms}|{ms}[oa{n}]")
        amix.append(f"[oa{n}]")
    mu = edit.get("music")
    if mu:
        p = find_asset(mu["file"], MUSIC_DIR)
        inputs += ["-stream_loop", "-1", "-ss", str(mu.get("start", 0)), "-i", str(p)]
        fd = tl.duration
        fc.append(f"[{n_in}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{fd:.3f},"
                  f"volume={mu.get('vol', 0.08)},afade=t=in:d={mu.get('fade_in', 0.3)},"
                  f"afade=t=out:st={max(0, fd - mu.get('fade_out', 1.0)):.3f}:d={mu.get('fade_out', 1.0)}[mus]")
        amix.append("[mus]")
        n_in += 1
    fc.append(f"{''.join(amix)}amix=inputs={len(amix)}:normalize=0:duration=first,"
              f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[aout]")

    (build / "graph.txt").write_text(";\n".join(fc))
    out = pdir / "renders" / "preview.mp4" if preview else (ROOT / edit["output"] if not Path(edit["output"]).is_absolute() else Path(edit["output"]))
    out.parent.mkdir(parents=True, exist_ok=True)
    venc = (["-c:v", "libx264", "-preset", "veryfast", "-crf", "26"] if preview else
            ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-profile:v", "high", "-pix_fmt", "yuv420p"])
    cmd = ["ffmpeg", "-v", "error", "-stats", "-y", *inputs, "-filter_complex_script", "graph.txt",
           "-map", f"[{final_v}]", "-map", "[aout]", "-t", f"{tl.duration:.3f}", *venc,
           "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, cwd=build, check=True)
    print(f"\n{len(tl.keep)} kept segments, {src_dur:.2f}s -> {tl.duration:.2f}s  ->  {out}")
    if preview:
        sheet = pdir / "renders" / "preview_sheet.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-vf",
                        "fps=1,scale=180:-1,tile=8x6:padding=4", "-frames:v", "1", str(sheet)], check=True)
        print("contact sheet ->", sheet)
    return out


if __name__ == "__main__":
    render(sys.argv[1], preview="--preview" in sys.argv)
