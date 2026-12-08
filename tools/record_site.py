"""Record a real browser loading a website and scrolling, as a crisp MP4 for a popup overlay.

  .venv/bin/python tools/record_site.py <url> <out.mp4> [--mobile] [--scroll 1800] [--scroll-time 3.0]
                                         [--hold-top 1.2] [--hold-end 0.8] [--click "Close"]
  .venv/bin/python tools/record_site.py <url> <out.png> --still [--mobile]      # screenshot for before/after

Uses Chrome DevTools screencast at 2-3x pixel density (much sharper than Playwright's built-in video),
captures the actual page load (blank -> painted), then an eased smooth scroll.
"""
import argparse
import base64
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

DESKTOP = dict(viewport={"width": 1280, "height": 800}, device_scale_factor=2)
MOBILE = dict(
    viewport={"width": 393, "height": 852}, device_scale_factor=3, is_mobile=True, has_touch=True,
    user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 "
               "(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1",
)

REJECT_LABELS = ["Reject all", "Reject All", "Decline all", "Decline", "Reject", "Only necessary",
                 "Necessary only", "Deny"]

DISMISS_LABELS = ["Not now", "No thanks", "Maybe later", "Dismiss", "Close"]

# Scrolls the window, or (for app-style pages that scroll inside a container) the biggest scrollable element.
SCROLL_JS = """([dist, ms]) => new Promise(res => {
  const doc = document.scrollingElement || document.documentElement;
  let el = doc;
  if (doc.scrollHeight - doc.clientHeight < 50) {
    let best = 0;
    for (const n of document.querySelectorAll('*')) {
      const cs = getComputedStyle(n);
      if (!/(auto|scroll|overlay)/.test(cs.overflowY)) continue;
      const room = n.scrollHeight - n.clientHeight;
      const area = n.clientWidth * n.clientHeight;
      if (room > 50 && area > best) { best = area; el = n; }
    }
  }
  const y0 = el.scrollTop, t0 = performance.now();
  const ease = p => p < .5 ? 4*p*p*p : 1 - Math.pow(-2*p + 2, 3)/2;
  el.style.scrollBehavior = 'auto';
  function step(now){ const p = Math.min(1, (now - t0)/ms);
    el.scrollTop = y0 + dist*ease(p); p < 1 ? requestAnimationFrame(step) : res(); }
  requestAnimationFrame(step);
})"""


def dismiss(page, extra=None):
    """Decline cookies and close promo popups (clicks every match that's visible)."""
    for label in ([extra] if extra else []) + REJECT_LABELS + DISMISS_LABELS:
        for loc in (page.get_by_role("button", name=label, exact=True), page.get_by_text(label, exact=True)):
            try:
                for k in range(loc.count()):
                    if loc.nth(k).is_visible():
                        loc.nth(k).click(timeout=1500)
                        page.wait_for_timeout(300)
            except Exception:
                pass


def sweep(page, box, secs, click_every=0):
    """Glide the mouse along a smooth looping path inside box so hover effects keep reacting."""
    import math
    x0, y0, x1, y1 = box
    cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    steps = max(int(secs * 30), 1)
    for k in range(steps):
        t = k / steps * 2 * math.pi * max(secs / 3.0, 1)
        x, y = cx + rx * math.sin(t), cy + ry * math.sin(2 * t)
        page.mouse.move(x, y)
        if click_every and k % max(int(click_every * 30), 1) == int(click_every * 15):
            page.mouse.click(x, y)
        page.wait_for_timeout(10)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("out")
    ap.add_argument("--mobile", action="store_true")
    ap.add_argument("--scroll", type=int, default=None, help="pixels to scroll (default ~2.2 screens)")
    ap.add_argument("--scroll-time", type=float, default=3.0)
    ap.add_argument("--hold-top", type=float, default=1.2)
    ap.add_argument("--hold-end", type=float, default=0.8)
    ap.add_argument("--click", default=None, help="extra button label to click during warm-up (e.g. a popup 'Close')")
    ap.add_argument("--viewport", default=None, help="CSS viewport WxH (default 1280x800, or the phone size with --mobile)")
    ap.add_argument("--still", action="store_true", help="save a PNG screenshot instead of a video (out should be .png)")
    ap.add_argument("--loaded", action="store_true", help="start recording only once the page is fully loaded")
    ap.add_argument("--sweep-click", type=float, default=0, help="with --sweep: click every N seconds (0 = never)")
    ap.add_argument("--setup", default=None,
                    help="python file run after warm-up with `page` in scope (e.g. tweak a demo's settings)")
    ap.add_argument("--css", default=None, help="extra CSS injected before the take (e.g. hide a floating promo button)")
    ap.add_argument("--sweep", default=None,
                    help="x0,y0,x1,y1 (CSS px): move the cursor around this box during --hold-top, "
                         "for hover-reactive demos (e.g. React Bits backgrounds)")
    ap.add_argument("--profile", default=None,
                    help="persistent browser profile dir (keeps logins), e.g. .browser-profile")
    ap.add_argument("--login", action="store_true",
                    help="with --profile: open a visible browser at the url so you can sign in yourself; "
                         "close the window when done (nothing is recorded)")
    a = ap.parse_args()

    prof = dict(MOBILE if a.mobile else DESKTOP)
    if a.viewport:   # e.g. 1100x860: a taller window, to fill a squarer card
        vw_, vh_ = (int(v) for v in a.viewport.lower().split("x"))
        prof["viewport"] = {"width": vw_, "height": vh_}
    vw, vh, dsf = prof["viewport"]["width"], prof["viewport"]["height"], prof["device_scale_factor"]
    tmp = Path(tempfile.mkdtemp(prefix="siterec_"))
    frames = []

    with sync_playwright() as p:
        if a.profile:
            ctx = p.chromium.launch_persistent_context(a.profile, headless=not a.login,
                                                       args=[f"--force-device-scale-factor={dsf}"], **prof)
            browser = ctx
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            if a.login:
                page.goto(a.url)
                print("Sign in in the browser window, then close it.")
                page.wait_for_event("close", timeout=0)
                ctx.close()
                return
        else:
            browser = p.chromium.launch(args=[f"--force-device-scale-factor={dsf}"])
            ctx = browser.new_context(**prof)
            page = ctx.new_page()
        # warm-up visit: decline cookie banners once (stored in the context) so the take is clean
        try:
            page.goto(a.url, wait_until="load", timeout=45000)
            page.wait_for_timeout(2500)
            dismiss(page, a.click)
        except Exception as e:
            print("warm-up warning:", e)
        if a.css:
            ctx.add_init_script(f"document.addEventListener('DOMContentLoaded',()=>{{const s=document.createElement('style');s.textContent={a.css!r};document.head.appendChild(s)}})")
            page.add_style_tag(content=a.css)
        if a.setup:
            exec(Path(a.setup).read_text(), {"page": page})
            page.evaluate("window.scrollTo(0,0)")
            page.wait_for_timeout(800)
        if a.still:
            page.wait_for_timeout(800)
            page.screenshot(path=a.out, full_page=False)
            browser.close()
            print("still ->", a.out)
            return
        if a.loaded:   # start the take on the fully loaded page (no loading moment)
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except Exception:
                pass
            page.evaluate("window.scrollTo(0,0)")
            page.wait_for_timeout(1500)
        else:
            page.goto("about:blank")
        cdp = ctx.new_cdp_session(page)

        def on_frame(ev):
            f = tmp / f"{len(frames):05d}.jpg"
            f.write_bytes(base64.b64decode(ev["data"]))
            frames.append((time.monotonic(), f))
            cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})

        cdp.on("Page.screencastFrame", on_frame)
        cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 95,
                                          "maxWidth": vw * dsf, "maxHeight": vh * dsf, "everyNthFrame": 1})
        t_start = time.monotonic()
        if not a.loaded:
            try:
                page.goto(a.url, wait_until="load", timeout=45000)
            except Exception as e:  # slow sites: keep whatever painted
                print("load warning:", e)
        if a.sweep:
            sweep(page, [float(v) for v in a.sweep.split(",")], a.hold_top, a.sweep_click)
        else:
            page.wait_for_timeout(int(a.hold_top * 1000))
        dist = a.scroll if a.scroll is not None else int(vh * 2.2)
        page.evaluate(SCROLL_JS, [dist, int(a.scroll_time * 1000)])
        page.wait_for_timeout(int(a.hold_end * 1000))
        t_end = time.monotonic()
        cdp.send("Page.stopScreencast")
        browser.close()

    if not frames:
        raise SystemExit("no frames captured")
    # concat list with real per-frame durations (screencast only emits on change)
    lst = tmp / "list.txt"
    with open(lst, "w") as fh:
        times = [t for t, _ in frames] + [t_end]
        # lead with the first frame from t_start so the 'loading' moment is kept
        times[0] = min(times[0], t_start)
        for k, (_, f) in enumerate(frames):
            fh.write(f"file '{f}'\nduration {max(times[k + 1] - times[k], 0.001):.4f}\n")
        fh.write(f"file '{frames[-1][1]}'\n")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-vf", "fps=30,scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p",
                    "-c:v", "libx264", "-crf", "14", "-preset", "slow", a.out], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(frames)} frames, {t_end - t_start:.1f}s -> {a.out}")


if __name__ == "__main__":
    main()
