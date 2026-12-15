"""Thumbnail for emil-skill, same half-split look as ui-ux-pro-max (wallpaper, white-box title, rounded card,
wallpaper, the white-box title on it, the screenshot as the same rounded card with a frosted ring and soft shadow,
then a hard seam to the face; face = source 11.21 s (the video's 0:02), full-width crop (less zoom), screenshot = the "after" site hero)."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, "tools")
from half_render import RECORDLY_WALLPAPERS, card_assets  # noqa: E402

W, H = 1080, 1920
B = "projects/emil-skill/build/"
TITLE = "3 tricks for better AI web design"
SHOT, CROP = "../media/after_full.take/00000.jpg", (0, 0, 2200, 1250)
LAY = {"card_radius": 26, "ring": 10, "ring_rgba": [255, 255, 255, 60]}   # same as half.json
CARD_W, GAP, PAD_BELOW = 900, 72, 56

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

# card geometry -> height of the wallpaper area
shot = Image.open(B + SHOT).convert("RGB").crop(CROP)
ch = round(shot.height * CARD_W / shot.width)
cx, cy_card = (W - CARD_W) // 2, by + bh + GAP
top_h = cy_card + ch + PAD_BELOW

# face: camera frame cropped in on head + shoulders, head (hair) top a little under the seam
src = Image.open(B + "thumb_face.png").convert("RGB")
CROP_X, CROP_W, HEAD_TOP_ORIG = 0, 2000, 1380
s = W / CROP_W
head_y = top_h + 30
y0 = HEAD_TOP_ORIG - head_y / s
img = src.crop((CROP_X, int(y0), CROP_X + CROP_W, int(y0 + H / s))).resize((W, H), Image.LANCZOS).convert("RGBA")

# top: blurred Recordly wallpaper (cover-scaled like the render's ffmpeg chain, gblur sigma 10)
wp = Image.open(Path(RECORDLY_WALLPAPERS) / "tahoe-light.jpg").convert("RGB")
k = max(W / wp.width, top_h / wp.height)
wp = wp.resize((round(wp.width * k), round(wp.height * k)), Image.LANCZOS)
wp = wp.crop(((wp.width - W) // 2, (wp.height - top_h) // 2, (wp.width - W) // 2 + W, (wp.height - top_h) // 2 + top_h))
img.paste(wp.filter(ImageFilter.GaussianBlur(10)), (0, 0))

# card: shadow + frosted ring, then the screenshot with rounded corners
card_assets(LAY, CARD_W, ch, cx, cy_card, top_h, B + "thumb_deco.png", B + "thumb_mask.png")
top = img.crop((0, 0, W, top_h))
top.alpha_composite(Image.open(B + "thumb_deco.png"))
top.paste(shot.resize((CARD_W, ch), Image.LANCZOS), (cx, cy_card), Image.open(B + "thumb_mask.png"))
img.paste(top, (0, 0))

d = ImageDraw.Draw(img)
d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=12, fill="white")
d.text((bx + px - l, by + py), TITLE, font=font, fill="black")
img.convert("RGB").save("Final/emil-skill_thumbnail.png")
print("font", size, "card", cx, cy_card, CARD_W, ch, "seam", top_h)
