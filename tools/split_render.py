"""Split-screen shorts (face cam on top, zoomed screen recording below). Separate from the standard edit.

  .venv/bin/python tools/split_render.py new <name> <cam.mp4>[:<screen.mp4>] [<cam2.mp4>[:<screen2.mp4>] ...]
        joins the clips in order, transcribes, writes projects/<name>/split.json, prints the transcript
  .venv/bin/python tools/split_render.py grab <name> <src_sec> [--cam]
        saves a source frame with a pixel grid (renders/grab_<sec>.jpg) for picking face / focus rects
  .venv/bin/python tools/split_render.py render <name> [--preview] [--layout split|bubble|card]

Config lives in projects/<name>/split.json (NOT edit.json, so the standard pipeline never touches it).
Each clip is a screen recording with the webcam baked in (Recordly bubble). The face panel is a crop of the
bubble; the screen panel is a moving crop of the screen ("focus" keyframes, eased pans/zooms).
An optional per-clip "screen" file (e.g. a Recordly export without auto-zoom) feeds the screen panel instead.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import (FPS, H, MUSIC_DIR, ROOT, SFX_DIR, W, Timeline, ass_color, ass_time,  # noqa: E402
                    clean_word, detect_silences, find_asset, probe)
from project import transcript  # noqa: E402

PY = sys.executable
RECORDLY_WALLPAPERS = "/Applications/Recordly.app/Contents/Resources/assets/wallpapers"
FONTS = ROOT / "assets" / "fonts"

# Layout presets. screen = [x, y, w, h] of the screen panel; face = [x, y, w, h] of the face, shape rect|rounded|circle.
LAYOUTS = {
    # face on the top half, screen on the bottom half (the @sourcetms reference)
    "split": {"screen": [0, 970, 1080, 950], "face": [0, 0, 1080, 960], "shape": "rect", "caption_y": 954},
    # screen fills the whole phone, face in a small circle bottom-left
    "bubble": {"screen": [0, 0, 1080, 1920], "face": [56, 1240, 380, 380], "shape": "circle", "caption_y": 1120,
               "caption_style": {"outline": 5, "outline_alpha": 0, "shadow": 2}},
    # screen as a big panel on top, face circle overlapping its bottom edge, captions under it
    "card": {"screen": [0, 0, 1080, 1220], "face": [380, 1070, 320, 320], "shape": "circle", "caption_y": 1520},
    # macOS look: Recordly wallpaper, screen as a big rounded card, full face in a rounded rect bottom-left
    "desk": {"wallpaper": "recordly:tahoe-light", "screen": [28, 200, 1024, 1090], "screen_radius": 30,
             "screen_shadow": True, "face": [40, 1220, 340, 372], "shape": "rounded", "radius": 60, "border": 0,
             "caption_x": 720, "caption_y": 1440, "caption_style": {"size": 96, "outline": 4, "outline_alpha": 0x30}},
    # screen on the top ~2/3, face circle bottom-left overlapping it, captions to the right of the face
    "stack": {"screen": [0, 0, 1080, 1300], "face": [60, 1230, 400, 400], "shape": "circle",
              "caption_x": 770, "caption_y": 1470, "caption_style": {"size": 96}},
}
LAYOUT_BASE = {"preset": "desk", "bg": "#0A0A0A", "face_anchor_y": 0.45, "sharpen": 0.7, "radius": 48,
               "border": 6, "border_color": "#FFFFFF", "shadow": True}


def get_layout(cfg):
    user = cfg.get("layout", {})
    lay = dict(LAYOUT_BASE)
    lay.update(LAYOUTS[user.get("preset", LAYOUT_BASE["preset"])])
    lay.update(user)
    return lay


def rounded_pngs(w, h, r, border, border_color, shadow, build, prefix):
    """<prefix>_mask.png (alpha) + <prefix>_frame.png (soft shadow + border under it). Returns frame offset."""
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=255)
    m.save(build / f"{prefix}_mask.png")
    pad = 50 if shadow else 0
    b = border
    fr = Image.new("RGBA", (w + 2 * (b + pad), h + 2 * (b + pad)), (0, 0, 0, 0))
    if shadow:
        ImageDraw.Draw(fr).rounded_rectangle([pad, pad + 12, pad + w + 2 * b, pad + h + 2 * b + 12],
                                             radius=r + b, fill=(0, 0, 0, 110))
        fr = fr.filter(ImageFilter.GaussianBlur(22))
    if b:
        hexc = border_color.lstrip("#")
        col = tuple(int(hexc[i:i + 2], 16) for i in (0, 2, 4)) + (255,)
        ImageDraw.Draw(fr).rounded_rectangle([pad, pad, pad + w + 2 * b - 1, pad + h + 2 * b - 1], radius=r + b, fill=col)
    fr.save(build / f"{prefix}_frame.png")
    return b + pad


def wallpaper_png(spec, build):
    """'recordly:<name>' (a wallpaper bundled with Recordly.app) or an image path -> 1080x1920 cover crop."""
    if spec.startswith("recordly:"):
        src = Path(RECORDLY_WALLPAPERS) / spec.split(":", 1)[1]
        if not src.suffix:
            src = next(src.parent.glob(src.name + ".*"))
    else:
        src = absp(spec)
    out = build / "wallpaper.png"
    ImageOps.fit(Image.open(src).convert("RGB"), (W, H), Image.LANCZOS).save(out)
    return out


CAPTION = {"font": "Georgia", "size": 104, "color": "#FFFFFF", "outline": 2.5, "outline_color": "#000000",
           "outline_alpha": 0x60, "shadow": 3, "shadow_alpha": 0x80, "max_words": 1}
TITLE = {"font": "TikTokSans-Caption.ttf", "size": 50, "x": 48, "y": 150, "pad_x": 22, "pad_y": 12, "radius": 10}

SKELETON = {
    "style": "split",
    "clips": [],
    "words": "words.json",
    "output": "",
    "layout": {"preset": "desk"},
    "title": {"text": "", "start": 0, "duration": 4},
    "cuts": {"max_gap": 0.35, "pad_before": 0.08, "pad_after": 0.12, "remove_words": [], "remove_times": [],
             "cut_silences": True, "silence_db": -35},
    "captions": {"enabled": True, "max_words": 1, "overrides": {}, "emphasis": [], "hide": []},
    "screen_avoid": None,
    "focus": [],
    "texts": [],
    "sfx": [],
    "music": None,
}


def rel(p):
    p = Path(p).resolve()
    return str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)


def absp(p):
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


# ---------------------------------------------------------------- sources
def build_sources(pdir, cfg):
    """Concat clips -> build/combined.mp4 (cam+audio) and build/combined_screen.mp4. Cached by clip list."""
    build = pdir / "build"
    build.mkdir(exist_ok=True)
    key = hashlib.md5(json.dumps([[c["source"], c.get("screen")] for c in cfg["clips"]]).encode()).hexdigest()
    stamp = build / "sources.key"
    cam, scr = build / "combined.mp4", build / "combined_screen.mp4"
    if stamp.exists() and stamp.read_text() == key and cam.exists() and scr.exists():
        return cam, scr
    for out, files in ((cam, [c["source"] for c in cfg["clips"]]),
                       (scr, [c.get("screen") or c["source"] for c in cfg["clips"]])):
        lst = build / (out.stem + ".txt")
        lst.write_text("".join(f"file '{absp(f)}'\n" for f in files))
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                            "-c", "copy", str(out)])
        if r.returncode != 0:   # mismatched codecs/sizes -> re-encode to the first clip's size
            (w0, h0), _, _ = probe(absp(files[0]))
            ins, fc = [], []
            for k, f in enumerate(files):
                ins += ["-i", str(absp(f))]
                fc.append(f"[{k}:v]scale={w0}:{h0},fps={FPS},setsar=1[v{k}];[{k}:a]aresample=48000[a{k}]")
            fc.append("".join(f"[v{k}][a{k}]" for k in range(len(files))) + f"concat=n={len(files)}:v=1:a=1[v][a]")
            subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fc), "-map", "[v]",
                            "-map", "[a]", "-c:v", "libx264", "-crf", "12", "-preset", "fast", "-c:a", "aac",
                            "-b:a", "256k", str(out)], check=True)
    stamp.write_text(key)
    return cam, scr


def clip_bounds(cfg):
    """[(start, end, clip)] in combined-source seconds."""
    out, acc = [], 0.0
    for c in cfg["clips"]:
        _, d, _ = probe(absp(c["source"]))
        out.append((acc, acc + d, c))
        acc += d
    return out


# ---------------------------------------------------------------- commands
def new(name, specs):
    pdir = ROOT / "projects" / name
    for d in ("media", "renders", "build"):
        (pdir / d).mkdir(parents=True, exist_ok=True)
    cfgp = pdir / "split.json"
    if cfgp.exists():
        cfg = json.load(open(cfgp))
    else:
        cfg = json.loads(json.dumps(SKELETON))
        for s in specs:
            cam, _, screen = s.partition(":")
            cfg["clips"].append({"source": rel(cam), "screen": rel(screen) if screen else None, "face": None})
        cfg["output"] = f"Final/{name}.mp4"
        cfgp.write_text(json.dumps(cfg, indent=2))
    cam, _ = build_sources(pdir, cfg)
    words = pdir / cfg["words"]
    if not words.exists():
        subprocess.run([PY, str(ROOT / "tools" / "transcribe.py"), str(cam), str(words)], check=True)
    transcript(name)
    print("\nClip boundaries (combined seconds):")
    for s, e, c in clip_bounds(cfg):
        print(f"  {s:7.2f} - {e:7.2f}  {c['source']}")


def grab(name, t, cam=False):
    pdir = ROOT / "projects" / name
    cfg = json.load(open(pdir / "split.json"))
    camf, scrf = build_sources(pdir, cfg)
    out = pdir / "renders" / f"grab_{t:g}{'_cam' if cam else ''}.jpg"
    raw = pdir / "build" / "grab.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", str(camf if cam else scrf),
                    "-frames:v", "1", str(raw)], check=True)
    im = Image.open(raw).convert("RGB")
    d = ImageDraw.Draw(im)
    font = ImageFont.truetype(str(FONTS / "TikTokSans-Caption.ttf"), 26)
    for x in range(0, im.width, 100):
        d.line([(x, 0), (x, im.height)], fill=(255, 255, 0) if x % 500 == 0 else (90, 90, 0), width=2 if x % 500 == 0 else 1)
        if x % 500 == 0:
            d.text((x + 4, 4), str(x), fill=(255, 255, 0), font=font)
    for y in range(0, im.height, 100):
        d.line([(0, y), (im.width, y)], fill=(255, 255, 0) if y % 500 == 0 else (90, 90, 0), width=2 if y % 500 == 0 else 1)
        if y % 500 == 0:
            d.text((4, y + 4), str(y), fill=(255, 255, 0), font=font)
    im.save(out, quality=85)
    print(out)


# ---------------------------------------------------------------- screen panel (python crop pipe)
def ease(u):
    u = min(max(u, 0.0), 1.0)
    return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


def focus_track(cfg, tl, sw, sh, aspect):
    """-> f(t_out) = (x0, y0, w, h) crop in screen-source pixels."""
    keys = []
    for f in cfg.get("focus", []):
        if "at_word" in f or "start" in f:
            t = tl.resolve(f)[0]
        else:                      # "src": combined-source seconds
            t = tl.map_near(f["src"]) + f.get("offset", 0)
        keys.append((t, f))
    keys.sort(key=lambda k: k[0])

    avoid = cfg.get("screen_avoid")    # [x, y, w, h] the crop must stay out of (the baked-in webcam bubble)

    def clamp(cx, cy, w):
        w = min(w, sw, sh * aspect)
        h = w / aspect
        x0 = min(max(cx - w / 2, 0), sw - w)
        y0 = min(max(cy - h / 2, 0), sh - h)
        if avoid:
            ax, ay, aw, ah = avoid
            if x0 < ax + aw and x0 + w > ax and y0 < ay + ah and y0 + h > ay:
                if h <= ay:                       # room above the bubble: slide up
                    y0 = min(y0, ay - h)
                else:                             # too tall: shrink until it fits above, keeping the center x
                    h = ay
                    w = h * aspect
                    x0 = min(max(cx - w / 2, 0), sw - w)
                    y0 = 0
        return x0, y0, w, h

    if not keys:
        return lambda t: clamp(sw / 2, sh / 2, sw)

    def rect(f):
        x0, y0, w, h = clamp(f["cx"], f["cy"], f["w"])
        return x0 + w / 2, y0 + h / 2, w

    rects = [rect(f) for _, f in keys]

    def at(t):
        i = max([k for k, (kt, _) in enumerate(keys) if kt <= t], default=0)
        cx, cy, w = rects[i]
        f = keys[i][1]
        d = f.get("ease", 0.6)
        if i > 0 and d > 0 and t < keys[i][0] + d:
            u = ease((t - keys[i][0]) / d)
            pcx, pcy, pw = rects[i - 1]
            # interpolate zoom geometrically so it reads as a camera move
            w = pw * (w / pw) ** u
            cx, cy = pcx + (cx - pcx) * u, pcy + (cy - pcy) * u
        return clamp(cx, cy, w)
    return at


def render_panel(cfg, tl, scrf, out, pw, ph, preview):
    (sw, sh), _, _ = probe(scrf)
    k = 0.5 if preview else 1.0
    dw, dh = int(sw * k) // 2 * 2, int(sh * k) // 2 * 2
    track = focus_track(cfg, tl, sw, sh, pw / ph)
    fc = [f"[0:v]trim={s:.3f}:{e:.3f},setpts=PTS-STARTPTS,fps={FPS}[v{i}]" for i, (s, e) in enumerate(tl.keep)]
    fc.append("".join(f"[v{i}]" for i in range(len(tl.keep))) + f"concat=n={len(tl.keep)}:v=1:a=0,"
              f"scale={dw}:{dh},format=rgb24[out]")
    gp = out.parent / "panel_graph.txt"
    gp.write_text(";\n".join(fc))
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(scrf), "-filter_complex_script", str(gp),
                            "-map", "[out]", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{pw}x{ph}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                            "-crf", "20" if preview else "12", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    fsize = dw * dh * 3
    n = 0
    total = int(tl.duration * FPS) + 1
    while True:
        buf = dec.stdout.read(fsize)
        if len(buf) < fsize:
            break
        im = Image.frombuffer("RGB", (dw, dh), buf, "raw", "RGB", 0, 1)
        x0, y0, w, h = track(n / FPS)
        frame = im.resize((pw, ph), Image.BICUBIC, box=(x0 * k, y0 * k, (x0 + w) * k, (y0 + h) * k))
        enc.stdin.write(frame.tobytes())
        n += 1
        if n % 150 == 0:
            print(f"\r  screen panel {n}/{total}", end="", flush=True)
    enc.stdin.close()
    dec.wait()
    enc.wait()
    print(f"\r  screen panel {n} frames -> {out.name}")


# ---------------------------------------------------------------- face crop
def face_crop(face, tw, th, anchor_y):
    """Largest rect of aspect tw:th inside face=[x,y,w,h], centered horizontally, anchored vertically."""
    x, y, w, h = face
    if w / h > tw / th:
        cw, ch = h * tw / th, h
    else:
        cw, ch = w, w * th / tw
    cx = x + (w - cw) / 2
    cy = y + (h - ch) * anchor_y
    return int(cw) // 2 * 2, int(ch) // 2 * 2, int(cx), int(cy)


# ---------------------------------------------------------------- captions / title
def build_ass(cfg, tl, path, lay):
    cs = dict(CAPTION, **lay.get("caption_style", {}), **cfg.get("caption_style", {}))
    cap = cfg["captions"]
    over = {int(k): v for k, v in cap.get("overrides", {}).items()}
    emph = set(cap.get("emphasis", []))
    hide = [tl.resolve(h) for h in cap.get("hide", [])]
    y = cs.get("y") or lay["caption_y"]
    oc = ass_color(cs["outline_color"], cs["outline_alpha"])
    shc = ass_color("#000000", cs["shadow_alpha"])
    lines = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 2",
        "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Cap,{cs['font']},{cs['size']},{ass_color(cs['color'])},&H000000FF,{oc},{shc},0,0,0,0,100,100,0,0,1,"
        f"{cs['outline']},{cs['shadow']},2,40,40,0,1",
        "Style: Txt,TikTok Sans Caption,80,&H00FFFFFF,&H000000FF,&H00000000,&H96000000,0,0,0,0,100,100,0,0,1,4,0,5,40,40,0,1",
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
            txt = over.get(w["i"], clean_word(w["w"]))
            if txt:
                kept.append({"i": w["i"], "t": txt, "s": ms, "e": tl.map(w["end"]) or tl.map_near(w["end"]),
                             "raw": w["w"]})
        chunks, cur = [], []
        for w in kept:
            if cur and (len(cur) >= cap.get("max_words", cs["max_words"]) or w["s"] - cur[-1]["e"] > 0.5):
                chunks.append(cur)
                cur = []
            cur.append(w)
            if w["raw"][-1:] in ".?!,;:":
                chunks.append(cur)
                cur = []
        if cur:
            chunks.append(cur)
        for n, ch in enumerate(chunks):
            s, e = ch[0]["s"], ch[-1]["e"] + 0.15
            if n + 1 < len(chunks) and chunks[n + 1][0]["s"] - ch[-1]["e"] < 0.6:
                e = chunks[n + 1][0]["s"]
            if any(a <= s < b for a, b in hide):
                continue
            txt = " ".join(f"{{\\i1}}{w['t']}{{\\i0}}" if w["i"] in emph else w["t"] for w in ch)
            lines.append(f"Dialogue: 1,{ass_time(s)},{ass_time(e)},Cap,,0,0,0,,{{\\pos({lay.get('caption_x', 540)},{y})}}{txt}")
    for tx in cfg.get("texts", []):
        s, e = tl.resolve(tx)
        tags = (f"\\pos({tx.get('x', 540)},{tx.get('y', 700)})\\an{tx.get('align', 5)}\\fn{tx.get('font', 'TikTok Sans Caption')}"
                f"\\fs{tx.get('size', 80)}\\c{ass_color(tx.get('color', '#FFFFFF'))}\\bord{tx.get('outline', 4)}")
        lines.append(f"Dialogue: 2,{ass_time(s)},{ass_time(e)},Txt,,0,0,0,,{{{tags}}}{tx['text']}")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def title_png(t, path):
    st = dict(TITLE, **{k: v for k, v in t.items() if k in TITLE})
    font = ImageFont.truetype(str(FONTS / st["font"]), st["size"])
    lines = t["text"].split("\n")
    asc, desc = font.getmetrics()
    lh = asc + desc
    tw = max(int(font.getlength(ln)) for ln in lines)
    bw, bh = tw + 2 * st["pad_x"], lh * len(lines) + 2 * st["pad_y"]
    im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=st["radius"], fill=(255, 255, 255, 255))
    for k, ln in enumerate(lines):
        d.text((st["pad_x"], st["pad_y"] + k * lh), ln, font=font, fill=(0, 0, 0, 255))
    im.save(path)
    return st["x"], st["y"]


# ---------------------------------------------------------------- render
def render(name, preview=False, preset=None):
    pdir = ROOT / "projects" / name
    cfg = json.load(open(pdir / "split.json"))
    if preset:                              # try another layout without editing split.json
        cfg["layout"] = {"preset": preset}
    lay = get_layout(cfg)
    words = json.load(open(pdir / cfg.get("words", "words.json")))["words"]
    camf, scrf = build_sources(pdir, cfg)
    _, src_dur, _ = probe(camf)
    c = cfg["cuts"]
    sil = detect_silences(camf, c.get("silence_db", -35), c["max_gap"]) if c.get("cut_silences", True) else []
    tl = Timeline(cfg, words, src_dur, sil)
    build = pdir / "build"
    fonts_link = build / "fonts"
    if not fonts_link.exists():
        fonts_link.symlink_to(FONTS)

    sx, sy, pw, ph = lay["screen"]
    fx0, fy0, fw, fh = lay["face"]
    pw, ph, fw, fh = pw // 2 * 2, ph // 2 * 2, fw // 2 * 2, fh // 2 * 2
    panel = build / ("panel_preview.mp4" if preview else "panel.mp4")
    render_panel(cfg, tl, scrf, panel, pw, ph, preview)
    build_ass(cfg, tl, build / "captions.ass", lay)

    bounds = clip_bounds(cfg)
    inputs = ["-i", str(camf), "-i", str(panel)]
    n_in = 2
    fc, vparts, aparts = [], [], []
    seg = 0
    for s, e in tl.keep:
        for cs_, ce_, clip in bounds:       # split segments at clip boundaries (each clip has its own face rect)
            a, b = max(s, cs_), min(e, ce_)
            if b - a < 0.02:
                continue
            face = clip.get("face")
            if not face:
                sys.exit(f"clip {clip['source']} has no 'face' rect: run `grab {name} <sec> --cam` and set it")
            cw, ch, cx, cy = face_crop(face, fw, fh, lay["face_anchor_y"])
            sharpen = f",unsharp=5:5:{lay['sharpen']}" if lay["sharpen"] and fw > cw else ""
            fc.append(f"[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS,crop={cw}:{ch}:{cx}:{cy},"
                      f"scale={fw}:{fh}:flags=lanczos{sharpen},fps={FPS},setsar=1[v{seg}]")
            d = b - a
            fc.append(f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.012,"
                      f"afade=t=out:st={max(0, d - 0.012):.3f}:d=0.012[a{seg}]")
            vparts.append(f"[v{seg}]")
            aparts.append(f"[a{seg}]")
            seg += 1
    fc.append("".join(v + a for v, a in zip(vparts, aparts)) + f"concat=n={seg}:v=1:a=1[face][voice]")
    loop = ["-loop", "1", "-framerate", str(FPS), "-t", f"{tl.duration + 0.5:.3f}", "-i"]
    if lay.get("wallpaper"):
        inputs += loop + [str(wallpaper_png(lay["wallpaper"], build))]
        fc.append(f"[{n_in}:v]format=yuv420p,setsar=1[bgc]")
        n_in += 1
    else:
        fc.append(f"color=c=0x{lay['bg'].lstrip('#')}:s={W}x{H}:r={FPS}:d={tl.duration + 0.5:.3f}[bgc]")
    cur = "bgc"

    def place(label, x, y, w, h, r, border, shadow, prefix):
        nonlocal cur, n_in, inputs
        if r <= 0 and not border and not shadow:
            fc.append(f"[{cur}][{label}]overlay={x}:{y}:eof_action=repeat[{prefix}_o]")
        else:
            off = rounded_pngs(w, h, r, border, lay["border_color"], shadow, build, prefix)
            inputs += loop + [str(build / f"{prefix}_frame.png")] + loop + [str(build / f"{prefix}_mask.png")]
            fc.append(f"[{cur}][{n_in}:v]overlay={x - off}:{y - off}[{prefix}_f]")
            fc.append(f"[{n_in + 1}:v]format=gray,scale={w}:{h}[{prefix}_m]")
            fc.append(f"[{label}]format=rgba[{prefix}_r];[{prefix}_r][{prefix}_m]alphamerge[{prefix}_a]")
            fc.append(f"[{prefix}_f][{prefix}_a]overlay={x}:{y}:eof_action=repeat[{prefix}_o]")
            n_in += 2
        cur = f"{prefix}_o"

    fc.append("[1:v]setpts=PTS-STARTPTS[pan]")
    place("pan", sx, sy, pw, ph, lay.get("screen_radius", 0), 0, lay.get("screen_shadow", False), "scr")
    shape = lay["shape"]
    fr_ = min(fw, fh) // 2 if shape == "circle" else (lay["radius"] if shape == "rounded" else 0)
    place("face", fx0, fy0, fw, fh, fr_, lay["border"] if shape != "rect" else 0,
          lay["shadow"] if shape != "rect" else False, "face")
    t = cfg.get("title") or {}
    if t.get("text"):
        tx, ty = title_png(t, build / "title.png")
        ts, te = tl.resolve(t, default_dur=4) if ("at_word" in t or "start" in t) else (0, tl.duration)
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{tl.duration + 0.5:.3f}", "-i", str(build / "title.png")]
        fc.append(f"[{cur}][{n_in}:v]overlay={tx}:{ty}:enable='between(t,{ts:.3f},{te:.3f})'[ti]")
        cur = "ti"
        n_in += 1
    scale = ",scale=540:960" if preview else ""
    fc.append(f"[{cur}]ass=captions.ass:fontsdir=fonts{scale}[vout]")

    amix = ["[voicefx]"]
    fc.append("[voice]highpass=f=75,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120:makeup=2[voicefx]"
              if cfg.get("voice_fx", True) else "[voice]anull[voicefx]")
    for k, it in enumerate(cfg.get("sfx", [])):
        st = tl.resolve(it)[0]
        inputs += ["-i", str(find_asset(it.get("file") or it["name"], SFX_DIR))]
        ms = int(round(st * 1000))
        fc.append(f"[{n_in}:a]aresample=48000,aformat=channel_layouts=stereo,volume={it.get('vol', 1.0)},"
                  f"adelay={ms}|{ms}[fx{k}]")
        amix.append(f"[fx{k}]")
        n_in += 1
    mu = cfg.get("music")
    if mu:
        inputs += ["-stream_loop", "-1", "-ss", str(mu.get("start", 0)), "-i", str(find_asset(mu["file"], MUSIC_DIR))]
        fd = tl.duration
        fo = mu.get("fade_out", 1.0)
        fc.append(f"[{n_in}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{fd:.3f},volume={mu.get('vol', 0.08)},"
                  f"afade=t=in:d={mu.get('fade_in', 0.3)},afade=t=out:st={max(0, fd - fo):.3f}:d={fo}[mus]")
        amix.append("[mus]")
        n_in += 1
    fc.append(f"{''.join(amix)}amix=inputs={len(amix)}:normalize=0:duration=first,"
              f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[aout]")

    (build / "graph.txt").write_text(";\n".join(fc))
    tag = f"_{preset}" if preset else ""
    out = pdir / "renders" / f"preview{tag}.mp4" if preview else absp(cfg["output"])
    out.parent.mkdir(parents=True, exist_ok=True)
    venc = (["-c:v", "libx264", "-preset", "veryfast", "-crf", "26"] if preview else
            ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-profile:v", "high", "-pix_fmt", "yuv420p"])
    subprocess.run(["ffmpeg", "-v", "error", "-stats", "-y", *inputs, "-filter_complex_script", "graph.txt",
                    "-map", "[vout]", "-map", "[aout]", "-t", f"{tl.duration:.3f}", *venc, "-r", str(FPS),
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)], cwd=build, check=True)
    print(f"\n{len(tl.keep)} kept segments, {src_dur:.2f}s -> {tl.duration:.2f}s  ->  {out}")
    if preview:
        sheet = pdir / "renders" / f"preview{tag}_sheet.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-vf",
                        "fps=1,scale=180:-1,tile=8x6:padding=4", "-frames:v", "1", str(sheet)], check=True)
        print("contact sheet ->", sheet)
    return out


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    cmd, name = sys.argv[1], sys.argv[2]
    if cmd == "new":
        new(name, sys.argv[3:])
    elif cmd == "grab":
        grab(name, float(sys.argv[3]), cam="--cam" in sys.argv)
    elif cmd == "render":
        lp = sys.argv[sys.argv.index("--layout") + 1] if "--layout" in sys.argv else None
        render(name, preview="--preview" in sys.argv, preset=lp)
    else:
        sys.exit(__doc__)
