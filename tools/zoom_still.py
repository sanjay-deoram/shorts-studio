"""Recordly/Cap-style zoom clip from a still of a web page: eased camera zooms + a smooth macOS cursor with clicks.

  capture <url> <out.png> [--viewport 1100x860] [--box name=css-selector ...]
      2x screenshot of the page (cookie/promo popups dismissed like record_site.py) plus out.json with each
      box's [x, y, w, h] in CSS px (first match of each selector).
  render <spec.json> <out.mp4>
      spec = {"image": "x.png", "boxes": "x.json" (optional), "duration": 7.35, "fps": 30, "out_w": 1650,
              "camera": [ {"t": 0, "view": "full"}, {"t": 4.25, "to": 5.0, "view": "title", "zoom": 2.3}, ... ],
              "cursor": [ {"t": 0, "at": [700, 600]}, {"t": 3.6, "to": 4.25, "at": "title"}, ... ],
              "clicks": [4.4, 6.5]}
      Coordinates are CSS px of the page. A camera key holds the previous view until "t", then eases to the new one
      by "to" (default t + 0.7). "view" is "full", a box name or [x, y, w, h]; with "zoom" the frame is the full
      page scaled down by that factor, centered on the box (clamped to the page). Cursor keys work the same way;
      a box name means its center. Paths are relative to the spec file.
"""
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).parent))


def capture(url, out, viewport="1100x860", boxes=()):
    from playwright.sync_api import sync_playwright
    from record_site import dismiss
    vw, vh = (int(v) for v in viewport.lower().split("x"))
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": vw, "height": vh}, device_scale_factor=2)
        page.goto(url, wait_until="networkidle")
        dismiss(page)
        page.wait_for_timeout(800)
        res = {}
        for spec in boxes:
            name, sel = spec.split("=", 1)
            r = page.evaluate("s => { for (const q of s.split('||')) { const e = document.querySelector(q.trim());"
                              " if (e) { const b = e.getBoundingClientRect(); return [b.x, b.y, b.width, b.height]; } }"
                              " return null; }", sel)
            if r:
                res[name] = [round(v, 1) for v in r]
            else:
                print(f"no match for {name}: {sel}")
        page.screenshot(path=out)
        b.close()
    Path(out).with_suffix(".json").write_text(json.dumps({"viewport": [vw, vh], "boxes": res}, indent=2))
    print(json.dumps(res, indent=2))


def ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u) if u < 1 else 1.0


def smoother(u):   # ease-in-out quint-ish, closer to Recordly's camera
    u = min(1.0, max(0.0, u))
    return u * u * u * (u * (6 * u - 15) + 10)


def keyed(keys, t, resolve, f=smoother):
    """Value at time t from keys [{t, to?, ...}]: hold, then ease to each key's target."""
    cur = resolve(keys[0])
    for k in keys[1:]:
        t0, t1 = k["t"], k.get("to", k["t"] + 0.7)
        if t <= t0:
            break
        nxt = resolve(k)
        u = f((t - t0) / max(1e-6, t1 - t0))
        cur = [a + (b - a) * u for a, b in zip(cur, nxt)]
        if t < t1:
            break
    return cur


def cursor_sprite(h):
    """macOS-style arrow: white with a black outline and a soft shadow; tip at (pad, pad)."""
    s = 4  # supersample
    pts = [(0, 0), (0, 16.5), (4.2, 12.6), (6.9, 18.8), (9.6, 17.6), (7, 11.6), (12.6, 11.6)]
    k = h / 18.8
    pad = int(h * 0.35)
    W, H = int(13 * k + 2 * pad), int(19 * k + 2 * pad)
    img = Image.new("RGBA", (W * s, H * s), (0, 0, 0, 0))
    P = [((x * k + pad) * s, (y * k + pad) * s) for x, y in pts]
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon([(x + 1.2 * k * s, y + 1.8 * k * s) for x, y in P], fill=(0, 0, 0, 110))
    sh = sh.filter(ImageFilter.GaussianBlur(1.6 * k * s))
    img.alpha_composite(sh)
    d = ImageDraw.Draw(img)
    d.polygon(P, fill=(0, 0, 0, 255))
    # inner white: shrink the outline toward its centroid
    cx, cy = sum(x for x, _ in P) / len(P), sum(y for _, y in P) / len(P)
    inset = 1.25 * k * s
    Q = []
    for x, y in P:
        dx, dy = x - cx, y - cy
        n = math.hypot(dx, dy) or 1
        Q.append((x - dx / n * inset * 1.6, y - dy / n * inset * 1.6))
    d.polygon(Q, fill=(255, 255, 255, 255))
    return img.resize((W, H), Image.LANCZOS), pad


def render(spec_path, out):
    spec_path = Path(spec_path)
    sp = json.loads(spec_path.read_text())
    base = spec_path.parent
    img = Image.open(base / sp["image"]).convert("RGB")
    meta = json.loads((base / sp["boxes"]).read_text()) if sp.get("boxes") else {"boxes": {}}
    boxes = meta["boxes"]
    vw, vh = meta.get("viewport") or [img.width / 2, img.height / 2]
    sc = img.width / vw                          # image px per CSS px
    fps, dur = sp.get("fps", 30), sp["duration"]
    ow = sp.get("out_w", 1650)
    oh = int(round(ow * vh / vw / 2)) * 2
    aspect = vw / vh

    def box(v):
        if v == "full":
            return [0, 0, vw, vh]
        return boxes[v] if isinstance(v, str) else v

    def view(k):
        x, y, w, h = box(k["view"])
        if "zoom" in k:
            cw = vw / k["zoom"]
            ch = cw / aspect
            cx, cy = x + w / 2, y + h / 2
        else:   # fit the box with a margin
            cw = max(w * 1.25, h * 1.25 * aspect)
            ch = cw / aspect
            cx, cy = x + w / 2, y + h / 2
        cw, ch = min(cw, vw), min(ch, vh)
        cx = min(max(cx, cw / 2), vw - cw / 2)
        cy = min(max(cy, ch / 2), vh - ch / 2)
        return [cx, cy, cw]

    def cur(k):
        a = k["at"]
        if isinstance(a, str):
            x, y, w, h = boxes[a]
            return [x + w * k.get("ax", 0.5), y + h * k.get("ay", 0.5)]
        return list(a)

    from cursor_effects import effects, ink
    sprite_fn = {"classic": cursor_sprite, "ink": ink}[sp.get("cursor_style", "classic")]
    sprite, pad = sprite_fn(int(sp.get("cursor_px", 22) * sc))
    clicks = sp.get("clicks", [])
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ow}x{oh}",
                             "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "14", "-preset", "medium",
                             "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    n = int(round(dur * fps))
    for i in range(n):
        t = i / fps
        frame = img.copy().convert("RGBA")
        cx, cy, cw = keyed(sp["camera"], t, view)
        if sp.get("cursor"):
            def position(at):
                return keyed(sp["cursor"], at, cur, f=ease)
            px, py = position(t)
            if sp.get("cursor_effects"):
                z, cx, cy = effects(frame, sp, t, position, sc, (vw / cw, cx, cy))
                cw = vw / max(1, z)
                cx = min(max(cx, cw / 2), vw - cw / 2)
                cy = min(max(cy, cw / aspect / 2), vh - cw / aspect / 2)
            press = max((1 - abs(t - c) / 0.12 for c in clicks if abs(t - c) < 0.12), default=0)
            # click ripple
            for c in clicks:
                u = (t - c) / 0.45
                if 0 <= u <= 1:
                    r = (8 + 26 * u) * sc
                    ov = Image.new("RGBA", frame.size, (0, 0, 0, 0))
                    ImageDraw.Draw(ov).ellipse([px * sc - r, py * sc - r, px * sc + r, py * sc + r],
                                               fill=(120, 120, 255, int(90 * (1 - u))))
                    frame.alpha_composite(ov)
            spr = sprite
            if press:
                f = 1 - 0.18 * press
                spr = sprite.resize((max(1, int(sprite.width * f)), max(1, int(sprite.height * f))), Image.LANCZOS)
                p2 = pad * f
            else:
                p2 = pad
            frame.alpha_composite(spr, (int(px * sc - p2), int(py * sc - p2)))
        ch = cw / aspect
        crop = frame.crop((int((cx - cw / 2) * sc), int((cy - ch / 2) * sc),
                           int((cx + cw / 2) * sc), int((cy + ch / 2) * sc)))
        proc.stdin.write(crop.convert("RGB").resize((ow, oh), Image.LANCZOS).tobytes())
    proc.stdin.close()
    proc.wait()
    print(f"{n} frames, {dur:.2f}s -> {out}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "capture":
        vp = a[a.index("--viewport") + 1] if "--viewport" in a else "1100x860"
        bx = [a[i + 1] for i, v in enumerate(a) if v == "--box"]
        capture(a[1], a[2], vp, bx)
    elif a and a[0] == "render":
        render(a[1], a[2])
    else:
        print(__doc__)
