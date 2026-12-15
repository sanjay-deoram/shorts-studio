"""Pop-up cards for the extra reference images (stack pop): 3-frame 80 ms scale-in, then held by the renderer."""
import subprocess
from PIL import Image, ImageDraw, ImageFilter
M = 'projects/emil-skill/media/'

def card(img_path, w, x, y, out):
    im = Image.open(M + img_path).convert('RGB'); h = round(w * im.height / im.width)
    def frame(sc, op):
        c = Image.new('RGBA', (1080, 960), (0, 0, 0, 0))
        cw, ch = round(w * sc), round(h * sc); cx, cy = x + (w - cw) // 2, y + (h - ch) // 2
        sh = Image.new('RGBA', c.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([cx - 10, cy + 4, cx + cw + 10, cy + ch + 24], 36, fill=(0, 0, 0, 120))
        c.alpha_composite(sh.filter(ImageFilter.GaussianBlur(24)))
        d = ImageDraw.Draw(c)
        d.rounded_rectangle([cx - 10, cy - 10, cx + cw + 9, cy + ch + 9], 36, fill=(255, 255, 255, 60))
        d.rounded_rectangle([cx - 10, cy - 10, cx + cw + 9, cy + ch + 9], 36, outline=(255, 255, 255, 110), width=2)
        m = Image.new('L', (cw, ch), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, cw - 1, ch - 1], 26, fill=255)
        c.paste(im.resize((cw, ch), Image.LANCZOS), (cx, cy), m)
        if op < 1: c.putalpha(c.getchannel('A').point(lambda v: int(v * op)))
        return c
    fr = [frame(.92, .45), frame(.97, .85), frame(1, 1)]
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', '1080x960', '-r', '30',
                          '-i', '-', '-c:v', 'qtrle', '-pix_fmt', 'argb', M + out], stdin=subprocess.PIPE)
    for f in fr: p.stdin.write(f.tobytes())
    p.stdin.close(); p.wait(); print(out)

card('ref_spacexsi_2.png', 800, 150, 170, 'pop_ref2.mov')
card('ref_spacexsi_3.png', 860, 110, 560, 'pop_ref3.mov')
