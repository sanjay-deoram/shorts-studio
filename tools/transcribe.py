"""Word-level transcription with mlx-whisper (runs locally on Apple Silicon).

Run: .venv/bin/python tools/transcribe.py <video> <out_words.json>
Output: {"words": [{"i", "w", "start", "end", "p"}...], "text": "..."}
The prompt nudges Whisper to KEEP filler words (um, uh) so we can cut them.
"""
import json
import sys

import mlx_whisper

MODEL = "mlx-community/whisper-large-v3-turbo"
PROMPT = ("Um, uh, so, like, okay. I mean, you know, um, let me, uh, redo that. "
          "Claude, Claude Code, Anthropic, MCP, RAG, API, AI agents, GitHub, Cursor, ChatGPT.")


def main(src, out):
    r = mlx_whisper.transcribe(
        src,
        path_or_hf_repo=MODEL,
        word_timestamps=True,
        initial_prompt=PROMPT,
        condition_on_previous_text=False,
        language="en",
    )
    words = []
    for seg in r["segments"]:
        for w in seg.get("words", []):
            words.append({
                "i": len(words),
                "w": w["word"].strip(),
                "start": round(float(w["start"]), 3),
                "end": round(float(w["end"]), 3),
                "p": round(float(w.get("probability", 1.0)), 3),
            })
    json.dump({"source": src, "words": words, "text": r["text"].strip()}, open(out, "w"), indent=1)
    print(f"{len(words)} words -> {out}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
