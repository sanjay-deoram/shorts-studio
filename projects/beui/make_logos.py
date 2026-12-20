"""Tailwind CSS / Framer Motion logo pop-ups for the top card: an eased pop-in (overshoot), then a slow, slight
wiggle (rotate + drift) for the whole hold. Writes transparent .mov clips placed with `clips` in half.json.

  .venv/bin/python projects/beui/make_logos.py
"""
import base64
import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
M = ROOT / "projects/beui/media"
FONT = (ROOT / "assets/fonts").resolve()
CW, CH = 720, 300          # clip canvas (px); the card sits centered in it
FPS, DUR = 30, 3.5

LOGOS = {
    "tailwind": ("Tailwind CSS", (M / "logos/tailwind.svg").read_text(), 64, "#06B6D4"),
    "motion": ("Framer Motion", (M / "logos/motion.svg").read_text(), 92, "#FFF312"),
}


def card_png(name):
    label, svg, mark_w, color = LOGOS[name]
    svg = svg.replace("<svg", f'<svg style="width:{mark_w}px;height:auto;fill:{color};color:{color}"', 1)
    geist = "data:font/ttf;base64," + base64.b64encode((FONT / "Geist-Caption.ttf").read_bytes()).decode()
    html = f"""<html><head><style>
      @font-face {{ font-family: G; src: url('{geist}'); }}
      html, body {{ margin: 0; background: transparent; }}
      .c {{ display: inline-flex; align-items: center; gap: 22px; padding: 30px 40px; border-radius: 30px;
            background: #111111; border: 2px solid rgba(255,255,255,.16); }}
      .c svg path {{ fill: {color}; }}
      .t {{ font-family: G, sans-serif; font-size: 50px; color: #fff; letter-spacing: -0.5px; }}
    </style></head><body><div class="c">{svg}<span class="t">{label}</span></div></body></html>"""
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(device_scale_factor=2)
        pg.set_content(html)
        pg.wait_for_timeout(300)
        out = M / f"logo_{name}.png"
        pg.locator(".c").screenshot(path=str(out), omit_background=True)
        b.close()
    im = Image.open(out).convert("RGBA")
    return im.resize((im.width // 2, im.height // 2), Image.LANCZOS)


def back_out(u, s=2.2):
    u -= 1
    return 1 + (s + 1) * u ** 3 + s * u ** 2


def clip(name, phase):
    card = card_png(name)
    # soft shadow + frosted ring like the screen card
    pad = 40
    base = Image.new("RGBA", (card.width + 2 * pad, card.height + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([pad, pad + 14, pad + card.width, pad + card.height + 14], 30,
                                         fill=(0, 0, 0, 150))
    base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)))
    ImageDraw.Draw(base).rounded_rectangle([pad - 8, pad - 8, pad + card.width + 7, pad + card.height + 7], 36,
                                           fill=(255, 255, 255, 60))
    base.alpha_composite(card, (pad, pad))
    out = M / f"logo_{name}.mov"
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{CW}x{CH}",
                          "-r", str(FPS), "-i", "-", "-c:v", "qtrle", "-pix_fmt", "argb", str(out)],
                         stdin=subprocess.PIPE)
    for i in range(int(DUR * FPS)):
        t = i / FPS
        u = min(1, t / 0.28)                       # pop-in: 0.28 s, scale 0.55 -> overshoot -> 1
        sc = 0.55 + 0.45 * back_out(u)
        op = min(1, t / 0.12)
        w = min(1, t / 0.5)                        # wiggle fades in after the pop
        ang = w * 2.6 * math.sin(2 * math.pi * 0.85 * t + phase)
        dx = w * 7 * math.sin(2 * math.pi * 0.55 * t + phase * 1.7)
        dy = w * 5 * math.sin(2 * math.pi * 0.7 * t + phase * 0.6 + 1)
        im = base.resize((max(1, round(base.width * sc)), max(1, round(base.height * sc))), Image.BICUBIC)
        im = im.rotate(ang, resample=Image.BICUBIC, expand=True)
        if op < 1:
            im.putalpha(im.getchannel("A").point(lambda v: int(v * op)))
        f = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        f.alpha_composite(im, (round((CW - im.width) / 2 + dx), round((CH - im.height) / 2 + dy)))
        p.stdin.write(f.tobytes())
    p.stdin.close()
    p.wait()
    print(out)


if __name__ == "__main__":
    clip("tailwind", 0.0)
    clip("motion", 2.1)
