---
name: split-screen
description: Make a screen-recording short for phones from Recordly / screen recordings with a webcam bubble — the screen as a big rounded card on the macOS wallpaper with the creator's full face in a rounded rect, one-word serif captions, white-box title (layout "desk"; older "split" face-top/screen-bottom layout from the @sourcetms TikTok also available). Use when the user invokes /split-screen or asks for this screen-recording style. This is a SEPARATE style from the standard shorts-studio edit; never apply it to normal edits.
---

# Screen-recording short (screen card + face)

**Keep this isolated from the standard pipeline.** It has its own tool (`tools/split_render.py`) and its own
config file (`projects/<name>/split.json`). Do not touch `tools/render.py`, `edit.json` or the .agents/standard-edit.md
style rules for this. The standard rules (3-word TikTok Sans captions at y=1280, gazi intro, popups) do NOT apply.
What does carry over: cutting dead air, the "last take is the keeper" rule for retakes, fixing Whisper
mishearings with `captions.overrides`, no punctuation in captions.

## The approved look (layout `desk`, the default)
User-approved on `projects/wifi-split` (2026-11-30). The user rejected the 50/50 face-top layout ("doesn't look
good, face doesn't have to take half the screen") and a perfect circle for the face.
- **Background: the same macOS wallpaper Recordly used** (`recordly:tahoe-light`, read from
  `/Applications/Recordly.app/Contents/Resources/assets/wallpapers/`). If a recording uses another one, find it by
  comparing the recording's edge strip against those files (lowest pixel difference wins).
- **Screen = the majority of the frame**: rounded card (radius 30, soft shadow) at [28, 200, 1024, 1090],
  panning/zooming to what's being talked about.
- **Face: the whole face**, in a rounded rectangle (radius 60, soft shadow, no border) at [40, 1220, 340, 372],
  bottom-left, overlapping the card's bottom edge. The crop is the whole Recordly bubble, so nothing is cut off.
- **Captions**: one word at a time, white Georgia 96, thin outline, to the right of the face (x 720, y 1440).
- **Title**: black TikTok Sans on a white rounded box, top-left (x 48, y 150), first ~4 s.
- No popups, gazi intro, SFX or music unless asked. The pans are the only motion.

Other presets (`--layout <name>` to compare without editing split.json; set `layout.preset` to switch):
`split` (face top half / screen bottom half, the @sourcetms reference), `stack` (screen top 2/3, face circle),
`card`, `bubble` (full-screen screen + face circle; only works with a recording that has no baked-in bubble).
Any layout key can be overridden in `split.json` `layout` (e.g. `"screen": [...]`, `"face": [...]`, `"wallpaper"`).

## Input
Screen recordings (usually Recordly) with the webcam bubble baked in, one or more clips played in order.
Recordly may also have an export **without auto-zoom** (the user called one `wifi_no_camera.mp4`; it still has the
bubble). If there is one, use it as the clip's `screen` source: our own pans look better on an un-zoomed take.
It must be the same recording (same length, in sync); check one frame of each at the same second.
Best possible input (suggest it): screen exported with the webcam off + the webcam as its own file.

## Workflow
1. **New project** (clips in play order, `cam[:screen]`):
   ```
   .venv/bin/python tools/split_render.py new <name> raw/a.mp4:raw/a_nozoom.mp4 raw/b.mp4
   ```
   Joins the clips (build/combined.mp4 + build/combined_screen.mp4), transcribes, writes `split.json`, prints the
   numbered transcript and each clip's start/end in combined seconds.
2. **Cuts.** Read the transcript. These takes are often rambly with many restarts: keep the last complete take
   of each sentence, drop half-finished ones, and list every cut for the user (`cuts.remove_words`). Overrides:
   `Wi` + `-Fi` → `"WiFi"` and `""`; "Cloud" → "Claude".
3. **Face rect + bubble.** `split_render.py grab <name> <sec> --cam` saves a frame with a 100 px grid
   (`renders/grab_<sec>_cam.jpg`). Set each clip's `"face": [x, y, w, h]` to the **whole** bubble (the Recordly
   bubble at 3024x1700 was `[2322, 932, 556, 616]`); the face mask's rounded corners hide the bubble's own corners.
   Set `"screen_avoid"` to the bubble area plus a margin (`[2310, 920, 580, 640]`) so the screen crop never shows
   the face twice. Check that the bubble doesn't move: tile the bubble area over time with ffmpeg `fps=1/4,crop,tile`.
4. **Focus keyframes** (the zooms). Make a contact sheet of `build/combined_screen.mp4` every 3 s to see what is
   on screen when, then `grab` the key moments for pixel coordinates. Each key says where the screen card looks:
   ```json
   {"at_word": 33, "cx": 2540, "cy": 640, "w": 640, "ease": 0.6, "note": "full prompt reply"}
   ```
   `cx, cy` = center and `w` = width of the crop in screen-source pixels; height follows the card's aspect.
   Anchor to the word where they start talking about that thing. Between keys it eases (cubic in/out, `ease`
   seconds, `0` = hard cut). Or use `"src": <combined sec>` instead of `at_word`.
   - Zoom so text is readable on a phone: `w` around 600–800 for a tweet/sidebar, 1100–1300 for a page of text.
     Avoid wide shots of a whole page (unreadable).
   - Content changes under a fixed crop when the recording scrolls or switches apps: add a key at that moment.
5. **Title**: `"title": {"text": "...", "start": 0, "duration": 4}`. Short, sentence case. Leave out
   `start`/`duration` to keep it the whole video. Use `\n` for two lines.
6. **Preview**: `.venv/bin/python tools/split_render.py render <name> --preview` (about 20 s for a 35 s video) →
   `renders/preview.mp4` + `preview_sheet.jpg`. Check with `tools/frames.py` at every focus key and a few
   captions: full face visible, readable screen text, no bubble in the screen card, no empty-looking card.
7. **Final**: `.venv/bin/python tools/split_render.py render <name>` → `Final/<name>.mp4`
   (H.264 CRF 17, AAC 192k, -14 LUFS).

## split.json
```jsonc
{
  "style": "split",
  "clips": [ { "source": "raw/a.mp4", "screen": "raw/a_nozoom.mp4", "face": [2322, 932, 556, 616] },
             { "source": "raw/b.mp4", "screen": null, "face": [2322, 932, 556, 616] } ],
  "words": "words.json", "output": "Final/<name>.mp4",
  "layout": { "preset": "desk" },                                  // + any overrides (screen, face, wallpaper, radius...)
  "screen_avoid": [2310, 920, 580, 640],                           // keep the screen crop off the baked-in bubble
  "title": { "text": "...", "start": 0, "duration": 4 },
  "cuts": { "max_gap": 0.35, "pad_before": 0.08, "pad_after": 0.12, "remove_words": [], "remove_times": [],
            "cut_silences": true, "silence_db": -35 },             // same semantics as edit.json (combined seconds)
  "captions": { "enabled": true, "max_words": 1, "overrides": {}, "emphasis": [], "hide": [] },
  "caption_style": {},                                             // optional overrides (font, size, y...)
  "focus": [ ... ],
  "texts": [], "sfx": [], "music": null                            // same as edit.json; default none
}
```

## Known limits
- The caption font (Georgia) and the wallpaper come from this Mac (system font, Recordly.app). They are not in the
  repo, so don't commit copies of them.
- The face comes from the Recordly bubble (about 550 px wide). In `desk` it's shown smaller than that, so it stays
  sharp. In `split` it gets stretched up and looks soft.
