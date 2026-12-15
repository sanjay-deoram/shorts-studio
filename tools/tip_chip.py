"""Command-chip clip for "number one / two / three" moments (Emil Kowalski / aiforui.dev style).

A dark-grey rounded card (`--style ink` = a solid black block like the captions) with a mono `$ /tip-1 emil-kowalski-skill [1/3]`: fades up out of a blur (ease-out quint,
0.35 s), types the command at 35 ms a letter with a block caret, holds, then blur-fades out. Writes a
transparent .mov (qtrle) the width of the frame; place it with a `clips` entry in edit.json / half.json.

  .venv/bin/python tools/tip_chip.py "/tip-1 emil-kowalski-skill" "[1/3]" projects/<name>/media/chip1.mov \
      [--hold 3.1] [--width-chars 26]
"""
import argparse
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "assets" / "fonts" / "PlexMono-Chip.ttf"
W, CH, FPS = 1080, 260, 30          # clip canvas; the card's top sits 60 px below the canvas top
SIZE, PADX, PADY, GAP, R = 40, 36, 28, 24, 22
CARD_TOP = 60


def ease(u):                          # ~cubic-bezier(.23, 1, .32, 1)
    u = min(1.0, max(0.0, u))
    return 1 - (1 - u) ** 5


def chip(cmd, count, out, hold=3.1, width_chars=None, enter=0.35, exit_=0.15, type_at=0.25, per_char=0.035,
         style="card"):
    f = ImageFont.truetype(str(FONT), SIZE)
    cw = f.getlength("M")
    typed_w = cw * (max(len(cmd), width_chars or 0) + 1.6)        # room for the caret
    dollar_w, count_w = f.getlength("$"), f.getlength(count)
    card_w = int(PADX * 2 + dollar_w + GAP + typed_w + GAP + count_w)
    asc, desc = f.getmetrics()
    card_h = int(PADY * 2 + asc + desc)
    x0 = (W - card_w) // 2
    box = [x0, CARD_TOP, x0 + card_w, CARD_TOP + card_h]

    base = Image.new("RGBA", (W, CH), (0, 0, 0, 0))
    d = ImageDraw.Draw(base)
    if style == "card":   # dark-grey rounded card with a hairline and soft shadow
        sh = Image.new("RGBA", (W, CH), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([box[0], box[1] + 20, box[2], box[3] + 20], R, fill=(0, 0, 0, 115))
        base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(25)))
        d.rounded_rectangle(box, R, fill=(22, 22, 22, 225))
        d.rounded_rectangle(box, R, outline=(255, 255, 255, 26), width=2)
    else:                 # ink: solid black, square corners, like the captions
        d.rectangle(box, fill=(0, 0, 0, 255))
    ty = CARD_TOP + PADY
    d.text((x0 + PADX, ty), "$", font=f, fill=(255, 255, 255, 128))
    d.text((box[2] - PADX - count_w, ty), count, font=f, fill=(255, 255, 255, 128))
    tx = x0 + PADX + dollar_w + GAP

    total = enter + hold + exit_
    n = int(round(total * FPS))
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{CH}",
                             "-r", str(FPS), "-i", "-", "-c:v", "qtrle", "-pix_fmt", "argb", str(out)],
                            stdin=subprocess.PIPE)
    cx, cy = W / 2, (box[1] + box[3]) / 2
    for i in range(n):
        t = i / FPS
        im = base.copy()
        k = 0 if t < type_at else min(len(cmd), int((t - type_at) / per_char))
        dd = ImageDraw.Draw(im)
        dd.text((tx, ty), cmd[:k], font=f, fill=(255, 255, 255, 255))
        caret_on = k < len(cmd) or int(t * 2.4) % 2 == 0
        if caret_on:
            cxp = tx + f.getlength(cmd[:k]) + 3
            dd.rectangle([cxp, ty + 4, cxp + cw * 0.55, ty + asc + desc - 4], fill=(255, 255, 255, 255))
        # enter / exit
        if t < enter:
            u = ease(t / enter)
            op, blur, dy, sc = u, 10 * (1 - u), 14 * (1 - u), 0.96 + 0.04 * u
        elif t > enter + hold:
            u = min(1, (t - enter - hold) / exit_)
            op, blur, dy, sc = 1 - u, 6 * u, 0, 1
        else:
            op, blur, dy, sc = 1, 0, 0, 1
        if sc != 1:
            sw, shh = int(W * sc), int(CH * sc)
            im2 = im.resize((sw, shh), Image.LANCZOS)
            im = Image.new("RGBA", (W, CH), (0, 0, 0, 0))
            im.alpha_composite(im2, (int(cx - cx * sc), int(cy - cy * sc)))
        if dy:
            im2 = Image.new("RGBA", (W, CH), (0, 0, 0, 0))
            im2.alpha_composite(im, (0, int(round(dy))))
            im = im2
        if blur > 0.3:
            im = im.filter(ImageFilter.GaussianBlur(blur))
        if op < 1:
            a = im.getchannel("A").point(lambda v: int(v * op))
            im.putalpha(a)
        proc.stdin.write(im.tobytes())
    proc.stdin.close()
    proc.wait()
    print(f"{out}  {total:.2f}s  card {card_w}x{card_h}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("count")
    ap.add_argument("out")
    ap.add_argument("--hold", type=float, default=3.1)
    ap.add_argument("--width-chars", type=int, default=None)
    ap.add_argument("--style", choices=["ink", "card"], default="card")
    a = ap.parse_args()
    chip(a.cmd, a.count, a.out, a.hold, a.width_chars, style=a.style)
