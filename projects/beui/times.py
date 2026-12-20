"""Print each kept word's edited time (same Timeline as half_render)."""
import json, sys
from pathlib import Path
sys.path.insert(0, "tools")
import render as R, half_render as HR
p = Path("projects/beui"); cfg = json.load(open(p / "half.json"))
src = HR.absp(cfg["source"]); words = json.load(open(p / cfg["words"]))["words"]
_, dur, _ = R.probe(src); c = cfg["cuts"]
sil = R.find_silences(src, c)
sil += [[a - c["pad_after"], b + c["pad_before"]] for a, b in R.detect_breaths(src, c)]
tl = R.Timeline(cfg, words, dur, sil, R.loudness_env(src)); HR.tighten(tl, src, c)
for w in tl.words:
    if w["i"] in tl.removed: continue
    print(w["i"], w["w"], tl.map_near(w["start"]), tl.map_near(w["end"]))
print("total", sum(e - s for s, e in tl.keep))
