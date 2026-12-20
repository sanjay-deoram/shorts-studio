"""Half/half short: screen recording on top, talking head on the bottom, captions on the seam.

  .venv/bin/python tools/half_render.py new <name> raw/cam.mp4 raw/screen.mov   # project + transcript + half.json
  .venv/bin/python tools/half_render.py render <name> [--preview]
  .venv/bin/python tools/half_render.py grab <name> <sec> [--screen]           # frame with a 100 px grid (source px)

A separate format from the standard edit (tools/render.py / edit.json) and from /split-screen.
Config: projects/<name>/half.json. The voice, cuts, captions, texts and sfx come from the camera file and use
the same rules and code as the standard edit (Timeline, build_ass in render.py). The screen recording has no
sync with the camera: `screen_segments` say which stretch of it plays under which part of the edit.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render as R  # noqa: E402

ROOT = R.ROOT
W, H, FPS = R.W, R.H, R.FPS
RECORDLY_WALLPAPERS = "/Applications/Recordly.app/Contents/Resources/assets/wallpapers"

SKELETON = {
    "style": "half",
    "source": "", "screen": "", "words": "words.json", "output": "",
    "layout": {"split": 960, "face_crop": None, "screen_style": "card",
               "bg": "recordly:tahoe-light", "bg_blur": 10},
    "cuts": {"max_gap": 0.35, "pad_before": 0.04, "pad_after": 0.07, "remove_words": [], "remove_times": [],
             "cut_silences": True, "silence_db": -30, "silence_min": 0.12, "overlap": 0.06,
             "drop_quiet": True, "cut_breaths": True,
             "tight_edges": {"db": -30, "lead": 0.03, "tail": 0.05}},
    "captions": {"enabled": True, "max_words": 3, "case": "lower", "overrides": {}, "emphasis": [], "hide": []},
    "caption_style": {"y": 960, "font": "Geist Caption", "size": 66, "color": "#FFFFFF",
                      "box": "#000000", "box_pad": 16},
    "screen_segments": [],
    "texts": [], "music": None,
    "sfx": [{"name": "u_1pruylktlg-riser-7-130957.mp3", "start": 0, "vol": 0.7}],
}


def rel(p):
    p = Path(p).resolve()
    return str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)


def absp(p):
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


def new(name, cam, screen):
    d = ROOT / "projects" / name
    for sub in ("media", "renders", "build"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    words = d / "words.json"
    if not words.exists():
        wav = d / "build" / "voice16k.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(absp(cam)), "-vn", "-ac", "1", "-ar", "16000", str(wav)],
                       check=True)
        subprocess.run([sys.executable, str(ROOT / "tools" / "transcribe.py"), str(wav), str(words)], check=True)
    cfg = d / "half.json"
    if not cfg.exists():
        c = json.loads(json.dumps(SKELETON))
        c["source"], c["screen"], c["output"] = rel(absp(cam)), rel(absp(screen)), f"Final/{name}.mp4"
        cfg.write_text(json.dumps(c, indent=2))
    subprocess.run([sys.executable, str(ROOT / "tools" / "project.py"), "transcript", name], check=True)


def grab(name, sec, screen=False):
    d = ROOT / "projects" / name
    c = json.load(open(d / "half.json"))
    src = absp(c["screen"] if screen else c["source"])
    out = d / "renders" / f"grab_{sec}_{'screen' if screen else 'cam'}.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(sec), "-i", str(src), "-frames:v", "1", "-vf",
                    "drawgrid=w=100:h=100:color=red@0.5:t=2", str(out)], check=True)
    print(out)


def card_geometry(lay, w, h, top_h):
    """Card size/position: the crop's aspect, as big as fits inside the top area minus padding."""
    px, py = lay.get("card_pad", [44, 56])
    maxw, maxh = W - 2 * px, top_h - 2 * py
    if w / h >= maxw / maxh:
        cw_, ch_ = maxw, int(round(maxw * h / w))
    else:
        cw_, ch_ = int(round(maxh * w / h)), maxh
    cw_, ch_ = cw_ // 2 * 2, ch_ // 2 * 2
    return cw_, ch_, (W - cw_) // 2, (top_h - ch_) // 2


def card_assets(lay, cw_, ch_, cx_, cy_, top_h, deco_path, mask_path):
    """deco = soft shadow + frosted outer ring (RGBA, full top area); mask = the card's rounded corners."""
    from PIL import Image, ImageDraw, ImageFilter
    r = int(lay.get("card_radius", 26))
    ring = int(lay.get("ring", 10))
    ring_rgba = tuple(lay.get("ring_rgba", [255, 255, 255, 60]))
    im = Image.new("RGBA", (W, top_h), (0, 0, 0, 0))
    sh = Image.new("RGBA", (W, top_h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([cx_ - ring, cy_ - ring + 14, cx_ + cw_ + ring, cy_ + ch_ + ring + 14],
                                         radius=r + ring, fill=(0, 0, 0, int(lay.get("shadow", 120))))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(26)))
    rg = Image.new("RGBA", (W, top_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(rg)
    d.rounded_rectangle([cx_ - ring, cy_ - ring, cx_ + cw_ + ring - 1, cy_ + ch_ + ring - 1], radius=r + ring,
                        fill=ring_rgba)
    d.rounded_rectangle([cx_ - ring, cy_ - ring, cx_ + cw_ + ring - 1, cy_ + ch_ + ring - 1], radius=r + ring,
                        outline=(255, 255, 255, min(255, ring_rgba[3] + 50)), width=2)
    im = Image.alpha_composite(im, rg)
    im.save(deco_path)
    m = Image.new("L", (cw_, ch_), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, cw_ - 1, ch_ - 1], radius=r, fill=255)
    m.save(mask_path)


def tighten(tl, src, c):
    """cuts.tight_edges: trim each kept piece to the real speech inside it (10 ms RMS windows above `db`), keeping
    `lead` s before the first loud window and `tail` s after the last, so no room tone or click is left at a cut.
    cuts.beats [{"after_word": i, "dur": s}]: then extend the piece holding word i by `dur` s of the real pause
    after it: a deliberate beat, only where the screen is showing something."""
    import numpy as np
    te = c.get("tight_edges")
    beats = c.get("beats", [])
    if not te and not beats:
        return
    te = te if isinstance(te, dict) else {}
    db_floor, lead, tail = te.get("db", -30), te.get("lead", 0.03), te.get("tail", 0.05)
    a = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000",
                                      "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32)
    win = 160
    n = len(a) // win
    db = 20 * np.log10(np.sqrt((a[:n * win].reshape(n, win) ** 2).mean(1)) + 1e-9)
    keep = []
    for s, e in tl.keep:
        if te:
            i0, i1 = int(s * 100), int(e * 100)
            loud = np.nonzero(db[i0:i1] > db_floor)[0]
            if len(loud):
                s = max(s, (i0 + loud[0]) / 100 - lead)
                e = min(e, (i0 + loud[-1] + 1) / 100 + tail)
        if e - s > 0.04:
            keep.append([s, e])
    for b in beats:
        w = tl.words[b["after_word"]]
        k = next((k for k, (s, e) in enumerate(keep) if s <= w["start"] + 0.05 <= e or s <= w["end"] - 0.05 <= e),
                 None)
        if k is None:
            print(f"beat: word {b['after_word']} not in a kept piece")
            continue
        nxt = keep[k + 1][0] if k + 1 < len(keep) else 1e9
        keep[k][1] = min(keep[k][1] + b["dur"], nxt)
    tl.keep = keep
    ov = float(c.get("overlap", 0))
    tl.ov = [0.0] + [min(ov, (keep[k - 1][1] - keep[k - 1][0]) / 2, (keep[k][1] - keep[k][0]) / 2)
                     for k in range(1, len(keep))]
    tl.offsets, acc = [], 0.0
    for (s, e), o in zip(keep, tl.ov):
        acc -= o
        tl.offsets.append(acc)
        acc += e - s
    tl.duration = acc


def render(name, preview=False):
    pdir = ROOT / "projects" / name
    cfg = json.load(open(pdir / "half.json"))
    words = json.load(open(pdir / cfg.get("words", "words.json")))["words"]
    src, scr = absp(cfg["source"]), absp(cfg["screen"])
    (cw, ch), src_dur, _ = R.probe(src)
    c = cfg["cuts"]
    sil = R.find_silences(src, c)
    if c.get("cut_breaths"):
        sil += [[a - c["pad_after"], b + c["pad_before"]] for a, b in R.detect_breaths(src, c)]
    # caption chunks break before each screen change and after any word in captions.breaks
    # (build_ass breaks on end punctuation; clean_word strips it again for display)
    removed = {i for a, b in c.get("remove_words", []) for i in range(a, b + 1)}
    brk = set(cfg["captions"].get("breaks", []))
    for sg in cfg["screen_segments"]:
        i = sg.get("at_word", 0) - 1
        while i in removed:
            i -= 1
        if "at_word" in sg:
            brk.add(i)
    for i in brk:
        if 0 <= i < len(words) and not words[i]["w"].endswith((".", "?", "!", ",")):
            words[i] = dict(words[i], w=words[i]["w"] + ".")
    tl = R.Timeline(cfg, words, src_dur, sil, R.loudness_env(src) if (c.get("drop_quiet") or c.get("silence_mode") == "rms") else None)
    tighten(tl, src, c)

    build = pdir / "build"
    build.mkdir(exist_ok=True)
    if not (build / "fonts").exists():
        os.symlink(ROOT / "assets" / "fonts", build / "fonts")
    # Whisper often starts a word a bit early, inside a pause the silence cutter removed; build_ass would then
    # treat the word as cut and drop it from the captions. Snap such starts to where the kept audio begins.
    for k, w in enumerate(tl.words):
        if w["i"] in tl.removed or tl.map(w["start"] + 0.01) is not None:
            continue
        seg = next((s for s, e in tl.keep if w["start"] < s < w["end"] - 0.02), None)
        if seg is not None:
            tl.words[k] = dict(w, start=seg)
    R.build_ass(cfg, tl, build / "captions.ass")

    lay = cfg.get("layout", {})
    split = int(lay.get("split", 960))          # top (screen) height; face gets the rest
    top_h, bot_h = split, H - split

    inputs, fc, n_in = ["-i", str(src)], [], 1
    # ---- bottom: cut camera (same cut/crossfade logic as render.py)
    vparts, aparts = [], []
    for k, (s, e) in enumerate(tl.keep):
        d = e - s
        # fps per piece, then trim to the exact length: the camera is often 23.976 fps, and trimming at its frame
        # boundaries then converting after the concat left a doubled frame (a visible hitch) at each cut
        fc.append(f"[0:v]trim={s + tl.ov[k]:.3f}:{e:.3f},setpts=PTS-STARTPTS,fps={FPS},"
                  f"trim=duration={d - tl.ov[k]:.4f},setpts=PTS-STARTPTS[v{k}]")
        fc.append(f"[0:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.012,"
                  f"afade=t=out:st={max(0, d - 0.012):.3f}:d=0.012[a{k}]")
        vparts.append(f"[v{k}]")
        aparts.append(f"[a{k}]")
    fc.append(f"{''.join(vparts)}concat=n={len(tl.keep)}:v=1:a=0[cv]")
    prev = aparts[0]
    if len(aparts) == 1:
        fc.append(f"{prev}anull[voice]")
    for k in range(1, len(aparts)):
        out = "[voice]" if k == len(aparts) - 1 else f"[ax{k}]"
        if tl.ov[k] > 0.005:
            fc.append(f"{prev}{aparts[k]}acrossfade=d={tl.ov[k]:.3f}:c1=tri:c2=tri{out}")
        else:
            fc.append(f"{prev}{aparts[k]}concat=n=2:v=0:a=1{out}")
        prev = out
    fx, fy, fw, fh = lay.get("face_crop") or [0, 0, cw, ch]
    fc.append(f"[cv]crop={fw}:{fh}:{fx}:{fy},scale={W}:{bot_h}:force_original_aspect_ratio=increase:flags=lanczos,"
              f"crop={W}:{bot_h},fps={FPS},setpts=N/{FPS}/TB,setsar=1,format=yuv420p[bot]")

    # ---- top: screen segments tile the edited timeline
    segs = cfg["screen_segments"]
    starts = [0.0] + [tl.resolve(sg)[0] for sg in segs[1:]]
    ends = starts[1:] + [tl.duration]
    tparts = []
    for n, (sg, t0, t1) in enumerate(zip(segs, starts, ends)):
        dur = t1 - t0
        if dur <= 0.02:
            continue
        # "file": a separate clip for this slot (e.g. a slow re-recorded scroll from record_site.py),
        # relative to the project folder; default is the main screen recording
        sfile = (pdir / sg["file"]) if sg.get("file") else scr
        pieces = sg.get("pieces") or [[0, R.probe(sfile)[1]]]
        plabels = []
        for m, (a, b) in enumerate(pieces):
            inputs += ["-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", str(sfile)]
            fc.append(f"[{n_in}:v]setpts=PTS-STARTPTS[p{n}_{m}]")
            plabels.append(f"[p{n}_{m}]")
            n_in += 1
        total = sum(b - a for a, b in pieces)
        speed = float(sg.get("speed") or total / dur)
        x, y, w, h = sg.get("crop") or [0, 0, *R.probe(sfile)[0]]
        fit = sg.get("fit", lay.get("screen_style", "card"))
        chain = (f"{''.join(plabels)}concat=n={len(plabels)}:v=1:a=0,setpts=PTS/{speed:.4f},fps={FPS},"
                 f"crop={w}:{h}:{x}:{y},setsar=1,tpad=stop_mode=clone:stop_duration={dur + 1:.2f},"
                 f"trim=duration={dur:.3f},setpts=PTS-STARTPTS")
        if fit == "card":
            # Recordly-style: rounded card with padding, frosted ring and soft shadow over a blurred background
            cw_, ch_, cx_, cy_ = card_geometry(lay, w, h, top_h)
            deco, mask = build / f"card_deco{n}.png", build / f"card_mask{n}.png"
            card_assets(lay, cw_, ch_, cx_, cy_, top_h, deco, mask)
            bg = lay.get("bg", "blur")
            fc.append(chain + f",split=2[sa{n}][sb{n}]")
            if bg == "blur":   # the screen itself, blurred: colors always match what's on the card
                fc.append(f"[sa{n}]scale={W}:{top_h}:force_original_aspect_ratio=increase,crop={W}:{top_h},"
                          f"gblur=sigma={lay.get('bg_blur', 40)},eq=brightness={lay.get('bg_brightness', -0.08)}:"
                          f"saturation=1.15,format=rgba[bg{n}]")
            else:              # a wallpaper image (e.g. one of Recordly's), optionally blurred
                bgp = (Path(RECORDLY_WALLPAPERS) / f"{bg.split(':', 1)[1]}.jpg") if bg.startswith("recordly:") else absp(bg)
                inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.3f}", "-i", str(bgp)]
                fc.append(f"[sa{n}]nullsink")
                fc.append(f"[{n_in}:v]scale={W}:{top_h}:force_original_aspect_ratio=increase,crop={W}:{top_h},"
                          f"gblur=sigma={lay.get('bg_blur', 0) or 0.01},setsar=1,format=rgba[bg{n}]")
                n_in += 1
            inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.3f}", "-i", str(deco)]
            fc.append(f"[bg{n}][{n_in}:v]overlay=0:0:shortest=1[bd{n}]")
            n_in += 1
            inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.3f}", "-i", str(mask)]
            fc.append(f"[sb{n}]scale={cw_}:{ch_}:flags=lanczos,format=rgba[sc{n}]")
            fc.append(f"[{n_in}:v]format=gray[mk{n}]")
            fc.append(f"[sc{n}][mk{n}]alphamerge[cd{n}]")
            from cursor_effects import card_camera
            move = card_camera(sg.get("card_punch"), W, top_h, FPS)
            fc.append(f"[bd{n}][cd{n}]overlay={cx_}:{cy_}:shortest=1{move},format=yuv420p,setsar=1[t{n}]")
            n_in += 1
        elif fit == "cover":
            fc.append(chain + f",scale={W}:{top_h}:force_original_aspect_ratio=increase:flags=lanczos,"
                      f"crop={W}:{top_h},format=yuv420p[t{n}]")
        else:   # contain: fit inside, then smear the edge pixels into the bars (no black bars)
            wide = w / h >= W / top_h
            sw = W if wide else int(round(top_h * w / h)) // 2 * 2
            sh = int(round(W * h / w)) // 2 * 2 if wide else top_h
            px, py = (W - sw) // 2, (top_h - sh) // 2
            fc.append(chain + f",scale={sw}:{sh}:flags=lanczos,pad={W}:{top_h}:{px}:{py},"
                      f"fillborders=left={px}:right={W - sw - px}:top={py}:bottom={top_h - sh - py}:mode=smear,"
                      f"format=yuv420p[t{n}]")
        tparts.append(f"[t{n}]")
    labels = tparts
    # both halves on the same exact 30 fps grid, or vstack repeats a face frame where the top switches segment
    fc.append(f"{''.join(labels)}concat=n={len(labels)}:v=1:a=0,fps={FPS},setpts=N/{FPS}/TB[top]")
    fc.append("[top][bot]vstack=inputs=2[base]")
    cur, n_in = R.add_clips(cfg, tl, pdir, "base", inputs, fc, n_in)   # tip chips, reference pop-ups
    scale = ",scale=540:960" if preview else ""
    fc.append(f"[{cur}]ass=captions.ass:fontsdir=fonts{scale}[vout]")

    # ---- audio: voice + sfx + music
    amix = ["[voicefx]"]
    fc.append("[voice]highpass=f=75,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120:makeup=2[voicefx]"
              if cfg.get("voice_fx", True) else "[voice]anull[voicefx]")
    for k, it in enumerate(cfg.get("sfx", [])):
        st = tl.resolve(it)[0]
        inputs += ["-i", str(R.find_asset(it.get("file") or it["name"], R.SFX_DIR))]
        ms = int(round(st * 1000))
        fc.append(f"[{n_in}:a]aresample=48000,aformat=channel_layouts=stereo,volume={it.get('vol', 1.0)},"
                  f"adelay={ms}|{ms}[fx{k}]")
        amix.append(f"[fx{k}]")
        n_in += 1
    mu = cfg.get("music")
    if mu:
        inputs += ["-stream_loop", "-1", "-ss", str(mu.get("start", 0)), "-i", str(R.find_asset(mu["file"], R.MUSIC_DIR))]
        fd = tl.duration
        fc.append(f"[{n_in}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{fd:.3f},"
                  f"volume={mu.get('vol', 0.08)},afade=t=in:d={mu.get('fade_in', 0.3)},"
                  f"afade=t=out:st={max(0, fd - mu.get('fade_out', 1.0)):.3f}:d={mu.get('fade_out', 1.0)}[mus]")
        amix.append("[mus]")
        n_in += 1
    fc.append(f"{''.join(amix)}amix=inputs={len(amix)}:normalize=0:duration=first,"
              f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[aout]")

    (build / "graph.txt").write_text(";\n".join(fc))
    out = pdir / "renders" / "preview.mp4" if preview else absp(cfg["output"])
    out.parent.mkdir(parents=True, exist_ok=True)
    venc = (["-c:v", "libx264", "-preset", "veryfast", "-crf", "26"] if preview else
            ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-profile:v", "high", "-pix_fmt", "yuv420p"])
    cmd = ["ffmpeg", "-v", "error", "-stats", "-y", *inputs, "-filter_complex_script", "graph.txt",
           "-map", "[vout]", "-map", "[aout]", "-t", f"{tl.duration:.3f}", *venc,
           "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, cwd=build, check=True)
    print(f"\n{len(tl.keep)} kept segments, {src_dur:.2f}s -> {tl.duration:.2f}s  ->  {out}")
    for n, (sg, t0, t1) in enumerate(zip(segs, starts, ends)):
        total = sum(b - a for a, b in sg.get("pieces") or [[0, 0]])
        print(f"  screen {n}: {t0:6.2f}-{t1:6.2f}s  src {total:5.1f}s  speed {float(sg.get('speed') or total / max(t1 - t0, .01)):.2f}x"
              f"  {sg.get('note', '')}")
    if preview:
        sheet = pdir / "renders" / "preview_sheet.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-vf",
                        "fps=1,scale=180:-1,tile=8x8:padding=4", "-frames:v", "1", str(sheet)], check=True)
        print("contact sheet ->", sheet)
    return out


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == "new":
        new(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == "render":
        render(sys.argv[2], preview="--preview" in sys.argv)
    elif cmd == "grab":
        grab(sys.argv[2], sys.argv[3], screen="--screen" in sys.argv)
    else:
        sys.exit(__doc__)
