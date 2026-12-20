"""Thumbnail for design-library (standard format, see .agents/standard-edit.md "Thumbnail / cover"): the video's first frame
(source 24.04 s = the final's 0:03) pushed down so the head sits just under the screenshot, the gap filled with the wall's color,
one white box with the title, and the inspicado homepage screenshot (730 px, square corners, no shadow)."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
P = "projects/design-library/"
TITLE = "A free alternative to Mobbin"
HEAD_TOP = 560          # hair top in the 1080x1920 frame
SHOT_W, GAP = 730, 80

# title box (one white box, one line, shrink from 60 px until it fits)
probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
size = 60
while True:
    font = ImageFont.truetype("assets/fonts/TikTokSans-Caption.ttf", size)
    l, t, r, b = probe.textbbox((0, 0), TITLE, font=font)
    if r - l + 56 <= 1000 or size <= 40:
        break
    size -= 1
px, py, cy = 28, 16, 200
asc, desc = font.getmetrics()
bw, bh = r - l + 2 * px, asc + desc + 2 * py
bx, by = (W - bw) // 2, cy - bh // 2

shot = Image.open(P + "media/home.png").convert("RGB")
sh = round(shot.height * SHOT_W / shot.width)
sx, sy = (W - SHOT_W) // 2, by + bh + GAP
push = sy + sh + 10 - HEAD_TOP

# background: frame pushed down, top filled with the wall's median color (ignoring the red decor) + light noise
face = Image.open(P + "build/thumb_face.png").convert("RGB")
a = np.asarray(face)[:120].reshape(-1, 3).astype(int)
wall = a[(a[:, 0] - a[:, 1]) < 25]
col = np.median(wall, axis=0)
rng = np.random.default_rng(0)
fill = np.clip(col + rng.normal(0, 2.5, (push + 150, W, 3)), 0, 255).astype(np.uint8)
bg = np.asarray(face.crop((0, 0, W, H - push))).copy()
canvas = np.zeros((H, W, 3), np.uint8)
canvas[push:] = bg
canvas[:push] = fill[:push]
fade = np.linspace(1, 0, 150)[:, None, None]
canvas[push:push + 150] = (fill[push:push + 150] * fade + bg[:150] * (1 - fade)).astype(np.uint8)
img = Image.fromarray(canvas)

img.paste(shot.resize((SHOT_W, sh), Image.LANCZOS), (sx, sy))
d = ImageDraw.Draw(img)
d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=12, fill="white")
d.text((bx + px - l, by + py), TITLE, font=font, fill="black")
img.save("Final/design-library_thumbnail.png")
print("font", size, "shot", sx, sy, SHOT_W, sh, "push", push)
