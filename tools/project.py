"""Project setup + transcript review.

  .venv/bin/python tools/project.py new <name> raw/<video>.mp4   # makes projects/<name>/, transcribes, writes edit.json
  .venv/bin/python tools/project.py transcript <name>        # numbered transcript: pauses, low-confidence words, likely retakes
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable

SKELETON = {
    "source": "",
    "words": "words.json",
    "output": "",
    "cuts": {
        "max_gap": 0.35,
        "pad_before": 0.08,
        "pad_after": 0.12,
        "remove_words": [],
        "remove_times": [],
    },
    "captions": {
        "enabled": True,
        "max_words": 3,
        "case": "as_spoken",
        "overrides": {},
        "emphasis": [],
        "hide": [],
    },
    "texts": [],
    "overlays": [],
    "sfx": [],
    "music": None,
}


def new(name, raw):
    raw = Path(raw).resolve()
    d = ROOT / "projects" / name
    (d / "media").mkdir(parents=True, exist_ok=True)
    (d / "renders").mkdir(exist_ok=True)
    words = d / "words.json"
    if not words.exists():
        subprocess.run([PY, str(ROOT / "tools" / "transcribe.py"), str(raw), str(words)], check=True)
    edit = d / "edit.json"
    if not edit.exists():
        e = json.loads(json.dumps(SKELETON))
        e["source"] = str(raw.relative_to(ROOT)) if raw.is_relative_to(ROOT) else str(raw)
        e["output"] = f"Final/{name}.mp4"
        edit.write_text(json.dumps(e, indent=2))
    transcript(name)


def norm(w):
    return re.sub(r"[^a-z0-9']", "", w.lower())


def transcript(name):
    d = ROOT / "projects" / name
    words = json.load(open(d / "words.json"))["words"]
    fillers = {"um", "uh", "umm", "uhh", "erm", "hmm"}
    line, out = [], []
    for k, w in enumerate(words):
        gap = w["start"] - words[k - 1]["end"] if k else w["start"]
        if gap > 0.6 and line:
            out.append(" ".join(line))
            line = []
            out.append(f"      ~~ pause {gap:.2f}s ~~")
        tag = f"[{w['i']}]{w['w']}"
        if norm(w["w"]) in fillers:
            tag += "(FILLER)"
        if w["p"] < 0.5:
            tag += "(?)"
        if not line:
            tag = f"{w['start']:7.2f}s  " + tag
        line.append(tag)
        if re.search(r"[.?!]$", w["w"]):
            out.append(" ".join(line))
            line = []
    if line:
        out.append(" ".join(line))
    print("\n".join(out))

    # likely retakes: same 3-word phrase said twice within 20s
    toks = [norm(w["w"]) for w in words]
    seen = {}
    flagged = []
    for k in range(len(toks) - 2):
        g = tuple(toks[k:k + 3])
        if "" in g:
            continue
        if g in seen and words[k]["start"] - words[seen[g]]["start"] < 20:
            flagged.append((seen[g], k, " ".join(g)))
        seen[g] = k
    if flagged:
        print("\nPossible retakes (first take usually gets cut):")
        for a, b, g in flagged:
            print(f"  '{g}' at word [{a}] ({words[a]['start']:.2f}s) and again at [{b}] ({words[b]['start']:.2f}s)")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "new":
        new(sys.argv[2], sys.argv[3])
    elif cmd == "transcript":
        transcript(sys.argv[2])
    else:
        sys.exit(__doc__)
