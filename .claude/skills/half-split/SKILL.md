---
name: half-split
description: Make a half/half short for phones — the screen recording fills the top half, the creator's talking-head camera fills the bottom half, and TikTok-style captions sit on the seam in the middle. Built for "with vs without" demos (e.g. a website designed without a skill, then with it) from a separate camera file and a separate, unsynced screen recording. Use when the user invokes /half-split or asks for the half-screen / "me on the bottom, screen on top" format. A SEPARATE style from the standard shorts-studio edit and from /split-screen; never apply it to normal edits.
---

# Half/half short (screen top, face bottom, captions on the seam)

**Keep this isolated.** Own tool (`tools/half_render.py`), own config (`projects/<name>/half.json`). Don't touch
`tools/render.py`, `edit.json` or the standard CLAUDE.md rules for it. First made on `projects/taste-skill`
(2026-12-04).

What carries over from the standard edit (same code; half_render imports `Timeline` and `build_ass` from render.py):
- **Zero dead air** cut settings (silence -30 dB, 0.12 s min, pads 0.04/0.07, overlap 0.06, drop_quiet,
  cut_breaths). Verify with `ffmpeg -i Final/<name>.mp4 -af silencedetect=n=-30dB:d=0.1 -f null -`
  (one ~0.10 s blip between words is fine).
- **Captions**: TikTok Sans Caption 80, white with black outline, 3 words max, no punctuation, hard cuts,
  `overrides` for mishearings ("Cloud" → "Claude", "scales" → "skills"). Position: **y = 960**, the seam
  between the two halves. **All lowercase** (user preference, 2026-12-04): `"case": "lower"` plus overrides
  turning "I", "I'm", "I'll", "I'd" into lowercase (render.py's "lower" keeps a capital I).
- half_render snaps a word whose Whisper start falls inside a removed pause to where the kept audio begins,
  so it isn't dropped from the captions. Still list the rendered captions
  (`grep ^Dialogue build/captions.ass | sed 's/.*}//'`) against the transcript: words in a cut-up retake
  can still go missing. Fix those with `overrides` (and `breaks`), or correct the word's times in `words.json`.
- Retakes: keep the last complete take. Flubs and "no, let me redo that" cues get cut.

Not used here (unless asked): gazi intro words, popups, SFX, music.

## Layout
- 1080x1920. Top `layout.split` px (default 960) = screen; the rest = face.
- **Face**: `layout.face_crop` = `[x, y, w, h]` of the camera frame *after* rotation (the Sony ZV-1F shoots
  vertical 2160x3840 with a rotation flag; ffmpeg auto-rotates). Use the bottom half's 9:8 aspect. The user found
  a tight head crop "too zoomed in": use the **full camera width** (taste-skill: `[0, 820, 2160, 1920]` = head,
  shoulders, mic and some desk).
- **Screen = Recordly-style card** (`layout.screen_style: "card"`, the default, user-approved 2026-12-04):
  each segment's `crop` becomes a rounded card (radius 26) with a **frosted outer ring** (10 px, white at 60/255
  alpha + a thin brighter edge) and a soft shadow, inset by `card_pad` `[44, 56]`, on a **slightly blurred
  Recordly wallpaper** (`"bg": "recordly:tahoe-light"`, `"bg_blur": 10`; read from
  `/Applications/Recordly.app/Contents/Resources/assets/wallpapers/`, so don't commit copies of it).
  The card takes the crop's aspect, as large as fits. `"bg": "blur"` uses the screen itself, blurred, but it goes
  near-black on dark pages and the card stops standing out, so the wallpaper is the default.
  Old full-bleed modes per segment: `"fit": "cover"` (crop must be 9:8) or `"fit": "contain"` (smeared edges).
- Crop off the macOS menu bar (top ~70-90 px at 2x) and the bottom ~100 px (link-hover URL tooltip, Dock).

## Screen segments: how the unsynced recording maps to the edit
`screen_segments` tile the edited timeline in order. Segment k plays from its `at_word` (first one starts at 0)
until the next segment's `at_word`. `pieces` are `[start, end]` stretches of the screen recording (source seconds),
played back to back and **sped up or slowed down to fill the segment exactly** (or set `"speed"` and the last
frame holds). The render prints each segment's speed: keep it about 1–2.5x; above that, pick shorter pieces.

**The "with the skill" result scrolls slowly (user preference, 2026-12-07).** When they say "here is the result of
the … skill", the page should scroll slowly and continuously to hold attention, not sit still or jump. Hand-made
screen recordings usually have static stretches and fast flicks, so re-record the real page (find the built site
on disk, e.g. with `mdfind`) with a slow eased scroll and give that segment its own `"file"` (relative to the
project; `pieces` default to the whole clip, `crop` to the full frame), at `"speed": 1`:
`record_site.py file:///…/index.html projects/<name>/media/x_scroll.mp4 --viewport 1100x860 --loaded --hold-top 1.8 --scroll 3700 --scroll-time 18 --hold-end 1.5`
Size `--scroll-time` to the segment's length (printed by the render) and use a ~1.28 viewport so the card fills
the top half (the default 1280x800 makes a short, wide card).

**When they name the skill, zoom into its GitHub repo like Recordly/Cap (user preference, 2026-12-08).** Show the
repo page, glide a macOS cursor to the repo title and zoom in as the skill's name is spoken, then pan/zoom to the
**Star count** and click it. Built with `tools/zoom_still.py` from a 2x still (no live recording needed):
`zoom_still.py capture <repo-url> media/repo.png --box 'title=strong[itemprop="name"] a'` (GitHub's Star button
has no stable selector: read its box off the PNG and add `"star_btn": [x, y, w, h]` in CSS px to `repo.json`),
then a spec like `projects/ui-ux-pro-max/media/repo_zoom.json` (camera keys with `zoom` 2.8 / 3.2, cursor keys,
`clicks`, `cursor_px` 30, tip just under each target so it doesn't cover the number) and
`zoom_still.py render media/repo_zoom.json media/repo_zoom.mp4`. Time the keys to the spoken words (edited
timeline); give the segment `"file": "media/repo_zoom.mp4"`, `"speed": 1`.

Typical story for a "without vs with" video:
1. Hook ("trying different Claude skills so you don't have to") → the Claude app / tool.
2. "here I'm going to design a website without the skill" → the prompt in the box (find the stretch where the
   whole prompt is visible; it can flicker while typing).
3. "here are the results without the skill" → design 1, hero + a quick scroll.
4. "here's the result with the skill" → design 2, hero, scroll through sections, back to hero.
Skip any stretch that shows the creator's notes/script, app switching, the Dock or a different browser zoom.
Captions automatically break before each segment change, so a caption never spans a screen switch;
`captions.breaks` adds breaks after other word indices.

## Workflow
1. Copy the inputs into `raw/` (Desktop screen recordings have a narrow no-break space before "PM" in the name:
   use a glob), then:
   ```
   .venv/bin/python tools/half_render.py new <name> raw/<cam>.mp4 raw/<screen>.mov
   ```
   Transcribes the camera audio, writes `half.json` and prints the numbered transcript.
2. **Cuts**: `remove_words` for retakes/flubs, `remove_times` for things inside stretched words.
3. **Map the screen recording**: contact sheet every 6 s, then every 2 s around the interesting parts:
   `ffmpeg -ss A -t D -i raw/<screen>.mov -vf "fps=1/2,scale=400:-1,drawtext=text='%{pts\:hms}':x=6:y=6:fontsize=22:fontcolor=yellow:box=1:boxcolor=black,tile=6x6" -frames:v 1 sheet.jpg`
   (add A to the printed times). `half_render.py grab <name> <sec> --screen` / without `--screen` for the camera
   gives a full frame with a 100 px grid for crop coordinates.
4. **Preview**: `.venv/bin/python tools/half_render.py render <name> --preview` → `renders/preview.mp4`
   (~1.5 min for a 35 s video: the 4K camera and 120 fps screen decode is the slow part).
   Check with `tools/frames.py` at every segment start and a few captions.
5. **Re-transcribe the render** (`tools/transcribe.py renders/preview.mp4 <scratch>.json`) and read it: Whisper
   often merges a retake into one stretched word in the first pass ("way cleaner, way, as you can tell, this looks
   way better"). Re-transcribe that source stretch alone for exact times and cut with `remove_times`.
6. **Final**: `.venv/bin/python tools/half_render.py render <name>` → `Final/<name>.mp4` (H.264 CRF 17, AAC 192k,
   -14 LUFS).

## Thumbnail (user preference, 2026-12-08)
Same look as the video's top half, not the standard wall-colour thumbnail: blurred Recordly `tahoe-light` wallpaper,
the white-box title (TikTok Sans Caption 60, one line, y ≈ 200), the screenshot as the same rounded card with frosted
ring + soft shadow (~900 px wide), then a hard seam to the face (camera frame cropped in on head + shoulders, the
frame the user picks). Template: `projects/ui-ux-pro-max/build/thumb.py` (imports `card_assets` from half_render).

## half.json
```jsonc
{
  "style": "half",
  "source": "raw/taste_cam.mp4",          // camera: picture for the bottom + all audio
  "screen": "raw/taste_screen.mov",       // screen recording (no audio needed, not synced)
  "words": "words.json", "output": "Final/<name>.mp4",
  "layout": { "split": 960, "face_crop": [0, 820, 2160, 1920], "screen_style": "card",
              "bg": "recordly:tahoe-light", "bg_blur": 10, "card_pad": [44, 56], "card_radius": 26,
              "ring": 10, "ring_rgba": [255, 255, 255, 60] },
  "cuts": { ... same as edit.json, zero-dead-air settings ... },
  "captions": { "max_words": 3, "case": "lower", "overrides": {"8": "skills"}, "breaks": [103], "emphasis": [], "hide": [] },
  "caption_style": { "y": 960 },
  "screen_segments": [
    { "note": "hook", "pieces": [[0.5, 6]], "crop": [1016, 620, 1500, 1333] },
    { "note": "prompt", "at_word": 45, "pieces": [[49, 54]], "crop": [1016, 620, 1500, 1333] },
    { "note": "without", "at_word": 96, "pieces": [[62, 65], [86, 92]], "crop": [450, 80, 2100, 1867] },
    { "note": "with (slow re-recorded scroll)", "at_word": 137, "file": "media/tessmere_scroll.mp4", "speed": 1.0 }
  ],
  "texts": [], "sfx": [], "music": null     // same schema as edit.json; default none
}
```
