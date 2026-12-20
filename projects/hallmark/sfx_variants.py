"""Render SFX variations of the hallmark short (Cigg pack) to renders/sfx/, then restore half.json (variation A)."""
import json, shutil, subprocess, sys
P = "projects/hallmark/"
def s(name, w, vol, off=0.0, note=""):
    d = {"note": note, "name": "cigg/" + name, "at_word": w, "vol": vol}
    if off: d["offset"] = off
    return d
V = {
  "B_clicks": [s("Clicks/Click - Pen 01", 11, 1.4, -0.04, "-> 3002"), s("Extras/Fingers - Snap 01", 24, 1.3, 0, "-> site"),
               s("Clicks/Click - Mouse", 26, 1.8, 0, "logo zoom"), s("Clicks/Click - Keyboard 01", 33, 2.0, 0, "AI slop zoom"),
               s("Clicks/Click - Pen 01", 60, 1.4, -0.04, "-> vantage"), s("Extras/Fingers - Snap 01", 67, 1.3, 0, "-> cobalt"),
               s("Extras/Ping Middle", 168, 1.3, 0, "comment link")],
  "C_cinematic": [s("Impacts/Impact - Punch", 11, 0.6, -0.10, "-> 3002 reveal"), s("Whooshes/Whoosh - Logo spin - Medium", 24, 0.35, -1.28, "-> site"),
                  s("Impacts/Impact - Subdrop", 33, 0.35, -0.13, "AI slop zoom"),
                  s("Whooshes/Whoosh - Smooth - Fast", 60, 0.7, -0.33, "-> vantage"), s("Whooshes/Whoosh - Smooth - Fast", 67, 0.7, -0.33, "-> cobalt"),
                  s("Impacts/Impact - Cinematic", 168, 0.5, -0.08, "comment link")],
  "D_paper_mech": [s("Extras/Book - Page Flip 01", 11, 1.0, -0.84, "-> 3002"), s("Mechanical Elements/1 mechanical elements gas", 24, 1.2, -0.31, "-> site"),
                   s("Clicks/Click - Lighter Flick", 26, 0.8, -0.22, "logo zoom"), s("Extras/Pop 01", 33, 1.1, 0, "AI slop zoom"),
                   s("Extras/Book - Page Flip 01", 60, 1.0, -0.84, "-> vantage"), s("Mechanical Elements/1mechanical elements torsion", 67, 2.2, -0.08, "-> cobalt"),
                   s("Clicks/Click - Snap 01", 168, 1.6, 0, "comment link")],
}
base = json.load(open(P + "build/half_A.json"))
try:
    for k, sfx in V.items():
        if sys.argv[1:] and k not in sys.argv[1:]:
            continue
        c = dict(base, sfx=sfx, output=P + f"renders/sfx/{k}.mp4")
        json.dump(c, open(P + "half.json", "w"), indent=2)
        subprocess.run([sys.executable, "tools/half_render.py", "render", "hallmark"], check=True, stdout=subprocess.DEVNULL)
        print("done", k, flush=True)
finally:
    shutil.copy(P + "build/half_A.json", P + "half.json")
