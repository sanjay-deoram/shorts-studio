"""Grab stills at given times and tile them into one image for quick review.

  .venv/bin/python tools/frames.py <video> <out.jpg> 0.5 2 7.25 ...      # times in seconds
  .venv/bin/python tools/frames.py <video> <out.jpg> --every 1.5          # evenly spaced
"""
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw


def main():
    src, out, *rest = sys.argv[1:]
    if rest and rest[0] == "--every":
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src],
                                   capture_output=True, text=True).stdout)
        step = float(rest[1])
        times = [round(i * step, 2) for i in range(int(dur / step) + 1) if i * step < dur - 0.1]
    else:
        times = [float(t) for t in rest]
    tmp = Path(tempfile.mkdtemp())
    tiles = []
    for k, t in enumerate(times):
        f = tmp / f"{k}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", src, "-frames:v", "1",
                        "-vf", "scale=360:-2", str(f)], check=True)
        if not f.exists():
            continue
        im = Image.open(f).convert("RGB")
        ImageDraw.Draw(im).rectangle([0, 0, 90, 30], fill=(0, 0, 0))
        ImageDraw.Draw(im).text((6, 8), f"{t:.2f}s", fill=(255, 255, 0))
        tiles.append(im)
    cols = min(len(tiles), 6)
    rows = (len(tiles) + cols - 1) // cols
    w, h = tiles[0].size
    sheet = Image.new("RGB", (cols * (w + 6), rows * (h + 6)), (40, 40, 40))
    for k, im in enumerate(tiles):
        sheet.paste(im, ((k % cols) * (w + 6), (k // cols) * (h + 6)))
    sheet.save(out, quality=88)
    print(out)


if __name__ == "__main__":
    main()
