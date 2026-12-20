"""Cap/Recordly-style clip of a LIVE web page: scripted eased scroll + a real moving mouse (hover effects and
scroll-triggered animations play for real), then a drawn macOS cursor, click ripples and a camera that zooms
in/out and follows the cursor. Like tools/zoom_still.py, but on a live recording instead of a still.

  .venv/bin/python tools/cursor_zoom.py record <spec.json>      # live take -> <spec>.take/ (frames + log)
  .venv/bin/python tools/cursor_zoom.py render <spec.json> <out.mp4>

spec = {
  "url": "http://localhost:4002", "viewport": [1100, 860], "duration": 9.9, "fps": 30, "out_w": 1650,
  "boxes": {"headline": "h1", "cta": "a.button"},     # CSS selectors, resolved before the take (page coords)
  "scroll": [ {"t": 4.6, "to": 9.6, "y": "bottom", "ease": "cruise"} ],  # ease scrollY to "y" (page px or
                                                     # "bottom") between t and to; "cruise" = steady speed
  "cursor": [ {"t": 0, "at": [700, 600]}, {"t": 3.2, "to": 3.8, "at": "headline", "ax": 0.3, "ay": 0.9} ],
  "clicks": [5.1],                                     # drawn press + ripple (no real click unless "real_clicks")
  "camera": [ {"t": 0, "zoom": 1}, {"t": 3.3, "to": 4.0, "zoom": 1.6, "at": "cursor"},
              {"t": 4.6, "to": 5.3, "zoom": 1} ],
  "follow_lag": 0.22                                   # seconds; camera center trails the cursor (Cap feel)
}
Cursor coordinates are VIEWPORT CSS px (where the mouse is on screen). A box name means the box's center in the
viewport at the scroll position of that moment (ax/ay pick another point in the box). Camera "at" is "cursor"
(follow), a box name, or [x, y]; "zoom" 1 = the full frame. A key holds the previous value until "t", then eases
to its own by "to" (default t + 0.7). Keep zooms subtle (1.3-2.0) unless asked.
"""
import base64
import json
import math
import subprocess
import sys
import time
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
from zoom_still import cursor_sprite, ease, smoother  # noqa: E402


def load(spec_path):
    sp = Path(spec_path)
    return sp, json.loads(sp.read_text())


def cruise(u, ramp=0.12):
    """Ease in, constant speed, ease out (trapezoid velocity): for long full-page scrolls."""
    u = min(1.0, max(0.0, u))
    r = ramp
    if u < r:
        return u * u / (2 * r * (1 - r))
    if u > 1 - r:
        return 1 - (1 - u) ** 2 / (2 * r * (1 - r))
    return (u - r / 2) / (1 - r)


def keyval(keys, t, resolve, f=smoother, default=None):
    """keys [{t, to?, ...}]: hold, then ease to each key's value; resolve(key, t) may depend on t."""
    if not keys:
        return default
    cur = resolve(keys[0], t)
    for k in keys[1:]:
        t0, t1 = k["t"], k.get("to", k["t"] + 0.7)
        if t <= t0:
            break
        nxt = resolve(k, t)
        u = (cruise if k.get("ease") == "cruise" else f)((t - t0) / max(1e-6, t1 - t0))
        cur = [a + (b - a) * u for a, b in zip(cur, nxt)]
        if t < t1:
            break
    return cur


class Script:
    def __init__(self, sp, boxes):
        self.sp, self.boxes = sp, boxes
        self.vw, self.vh = sp.get("viewport", [1100, 860])

    def scroll(self, t):
        keys = [{"t": 0, "y": self.sp.get("scroll_start", 0)}] + self.sp.get("scroll", [])
        bottom = self.sp.get("page_bottom", 0)
        return keyval(keys, t, lambda k, _: [bottom if k["y"] == "bottom" else k["y"]], f=smoother)[0]

    def point(self, name_or_xy, t, ax=0.5, ay=0.5):
        if isinstance(name_or_xy, str):
            x, y, w, h = self.boxes[name_or_xy]
            return [x + w * ax, y + h * ay - self.scroll(t)]
        return list(name_or_xy)

    def cursor(self, t):
        return keyval(self.sp.get("cursor", []), t,
                      lambda k, tt: self.point(k["at"], tt, k.get("ax", 0.5), k.get("ay", 0.5)),
                      f=ease, default=[self.vw * 0.6, self.vh * 0.6])


def record(spec_path):
    from playwright.sync_api import sync_playwright
    from record_site import dismiss
    spec_path, sp = load(spec_path)
    vw, vh = sp.get("viewport", [1100, 860])
    take = spec_path.with_suffix(".take")
    take.mkdir(exist_ok=True)
    for f in take.glob("*.jpg"):
        f.unlink()
    frames = []
    with sync_playwright() as p:
        # "headed": headless Chromium throttles some WebGL canvases (linear.app/signals) to a few frames a second
        b = p.chromium.launch(args=["--force-device-scale-factor=2"], headless=not sp.get("headed"))
        ctx = b.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2)
        page = ctx.new_page()
        page.goto(sp["url"], wait_until="load", timeout=45000)
        page.wait_for_timeout(2000)
        dismiss(page)
        if sp.get("css"):
            page.add_style_tag(content=sp["css"])
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        page.evaluate("document.documentElement.style.scrollBehavior='auto'; window.scrollTo(0,0)")
        boxes = {}
        for name, sel in sp.get("boxes", {}).items():
            r = page.evaluate("s => { for (const q of s.split('||')) { const e = document.querySelector(q.trim());"
                              " if (e) { const b = e.getBoundingClientRect();"
                              " return [b.x, b.y + scrollY, b.width, b.height]; } } return null; }", sel)
            if r:
                boxes[name] = [round(v, 1) for v in r]
            else:
                print(f"no match for {name}: {sel}")
        boxes.update(sp.get("manual_boxes", {}))
        sp["page_bottom"] = page.evaluate("document.scrollingElement.scrollHeight - innerHeight")
        script = Script(sp, boxes)
        page.evaluate(f"window.scrollTo(0,{script.scroll(0)})")
        page.mouse.move(*script.cursor(0))
        page.wait_for_timeout(1200)
        cdp = ctx.new_cdp_session(page)

        def on_frame(ev):
            f = take / f"{len(frames):05d}.jpg"
            f.write_bytes(base64.b64decode(ev["data"]))
            frames.append([time.monotonic(), f.name])
            try:
                cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})
            except Exception:   # the browser closed between a frame and its ack
                pass

        cdp.on("Page.screencastFrame", on_frame)
        cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 95, "maxWidth": vw * 2,
                                          "maxHeight": vh * 2, "everyNthFrame": 1})
        page.wait_for_timeout(300)
        t0 = time.monotonic()
        dur = sp["duration"]
        clicks = sorted(sp.get("clicks", [])) if sp.get("real_clicks") else []
        while True:
            t = time.monotonic() - t0
            if t > dur + 0.2:
                break
            page.evaluate(f"window.scrollTo(0,{script.scroll(t):.1f})")
            x, y = script.cursor(t)
            page.mouse.move(x, y)
            if clicks and t >= clicks[0]:
                clicks.pop(0)
                if sp.get("click_selector"):   # some pages (linear.app/signals) ignore raw mouse clicks
                    page.eval_on_selector(sp["click_selector"], "e => e.click()")
                else:
                    page.mouse.click(x, y)
            page.wait_for_timeout(8)
        cdp.send("Page.stopScreencast")
        b.close()
    log = {"t0": t0, "frames": [[round(ts - t0, 4), n] for ts, n in frames], "boxes": boxes,
           "page_bottom": sp["page_bottom"]}
    (take / "log.json").write_text(json.dumps(log))
    print(f"{len(frames)} frames, boxes {json.dumps(boxes)} -> {take}")


def render(spec_path, out):
    spec_path, sp = load(spec_path)
    take = spec_path.with_suffix(".take")
    log = json.loads((take / "log.json").read_text())
    sp["page_bottom"] = log.get("page_bottom", 0)
    script = Script(sp, log["boxes"])
    vw, vh = script.vw, script.vh
    fps, dur = sp.get("fps", 30), sp["duration"]
    ow = sp.get("out_w", 1650)
    oh = int(round(ow * vh / vw / 2)) * 2
    first = Image.open(take / log["frames"][0][1])
    sc = first.width / vw
    from cursor_effects import effects, ink
    sprite_fn = {"classic": cursor_sprite, "ink": ink}[sp.get("cursor_style", "classic")]
    sprite, pad = sprite_fn(int(sp.get("cursor_px", 24) * sc))
    clicks = sp.get("clicks", [])
    n = int(round(dur * fps))

    # camera: zoom eased between keys; center target eased between keys, then low-passed (follow lag)
    def cam_target(k, t):
        at = k.get("at", "cursor")
        c = script.cursor(t) if at == "cursor" else script.point(at, t, k.get("ax", 0.5), k.get("ay", 0.5))
        return [k.get("zoom", 1.0)] + c
    keys = sp.get("camera", [{"t": 0, "zoom": 1}])
    raw = [keyval(keys, i / fps, cam_target) for i in range(n)]
    a = 1 - math.exp(-1 / (fps * max(1e-3, sp.get("follow_lag", 0.22))))
    cx, cy = raw[0][1], raw[0][2]
    cams = []
    for z, tx, ty in raw:
        cx, cy = cx + (tx - cx) * a, cy + (ty - cy) * a
        cams.append((z, cx, cy))

    fr = log["frames"]
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ow}x{oh}",
                             "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "14", "-preset", "medium",
                             "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    j, cache = 0, {}
    for i in range(n):
        t = i / fps
        while j + 1 < len(fr) and fr[j + 1][0] <= t:
            j += 1
        name = fr[j][1]
        if name not in cache:
            cache = {name: Image.open(take / name).convert("RGBA")}
        frame = cache[name].copy()
        px, py = script.cursor(t)
        z, ccx, ccy = effects(frame, sp, t, script.cursor, sc, cams[i])
        for c in clicks:
            u = (t - c) / 0.45
            if 0 <= u <= 1:
                r = (8 + 24 * u) * sc
                ov = Image.new("RGBA", frame.size, (0, 0, 0, 0))
                ImageDraw.Draw(ov).ellipse([px * sc - r, py * sc - r, px * sc + r, py * sc + r],
                                           fill=(255, 255, 255, int(110 * (1 - u))),
                                           outline=(0, 0, 0, int(60 * (1 - u))), width=max(1, int(sc)))
                frame.alpha_composite(ov)
        press = max((1 - abs(t - c) / 0.12 for c in clicks if abs(t - c) < 0.12), default=0)
        f = 1 - 0.18 * press
        spr = sprite if f == 1 else sprite.resize((max(1, int(sprite.width * f)), max(1, int(sprite.height * f))),
                                                  Image.LANCZOS)
        frame.alpha_composite(spr, (int(px * sc - pad * f), int(py * sc - pad * f)))
        cw = vw / max(1.0, z)
        ch = cw * vh / vw
        ccx = min(max(ccx, cw / 2), vw - cw / 2)
        ccy = min(max(ccy, ch / 2), vh - ch / 2)
        box = (int((ccx - cw / 2) * sc), int((ccy - ch / 2) * sc), int((ccx + cw / 2) * sc), int((ccy + ch / 2) * sc))
        proc.stdin.write(frame.crop(box).convert("RGB").resize((ow, oh), Image.LANCZOS).tobytes())
    proc.stdin.close()
    proc.wait()
    print(f"{n} frames, {dur:.2f}s -> {out}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "record":
        record(a[1])
    elif a and a[0] == "render":
        render(a[1], a[2])
    else:
        print(__doc__)
