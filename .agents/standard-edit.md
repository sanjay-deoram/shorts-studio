# Shorts editing studio

**This format and style is the standard for every video going forward** (approved on `projects/design-short`). Use
that project's `edit.json` as the template for new edits.

A second, separate format (screen recording as a big card on the macOS wallpaper + face in a rounded rect) lives in the `/split-screen` skill
(`.agents/skills/split-screen/`, `tools/split_render.py`, `projects/<name>/split.json`). Only use it when asked;
nothing below applies to it, and it never changes the standard edit.

A third format (screen recording on the top half, face on the bottom half, captions on the seam; for "without vs
with" demos from a camera file + an unsynced screen recording) lives in the `/half-split` skill
(`.agents/skills/half-split/`, `tools/half_render.py`, `projects/<name>/half.json`). Same rule: only when asked.

Vertical short-form videos (YouTube Shorts, Instagram Reels, TikTok) made **for phones**: 1080x1920, 30 fps.
The goal is edits that feel **human-made**, not "AI-edited". Most visual interest comes from real screen
recordings, screenshots and text, **not** motion graphics.

## The style (non-negotiable unless the user says otherwise in this conversation)

### Captions: ink blocks (user's pick, 2026-12-14, from the spacexsi.com look; replaces the TikTok outline style)
- White **Geist** (medium) on a **solid black block**, square corners, no outline:
  `"caption_style": {"font": "Geist Caption", "size": 66, "color": "#FFFFFF", "box": "#000000", "box_pad": 16}`
  (plus `"y"` for the format). Put this in every new edit.json / half.json. Without `box` the renderer falls back
  to the old TikTok Sans outline style (`TikTok Sans Caption` 80, outline 5), which older projects still use.
- **3 words max on screen at a time.** A chunk also ends early at a natural phrase break (end of sentence or comma) or a pause.
- **No punctuation:** no periods, commas or dashes (and no ? or !). Apostrophes stay (`it's`, `you'll`).
  Hyphenated words become two words.
- Position: **bottom third** of the screen, centered at y=1280 (2/3 of the way down). That keeps them above the
  TikTok/Reels UI (caption bar, buttons) and off the face.
- Hard cuts between chunks. **No** bouncing, karaoke word-highlighting, typewriter or scale-pop on captions.
- Fix misheard words with `captions.overrides` (Whisper often hears "Claude" as "Cloud"). Always check the transcript for this.
- Optional emphasis word (only when the user asks, or for the intro): yellow `#F5D90A` italic `Instrument Serif`,
  inline in the caption (`captions.emphasis`). This is the "weird text for certain words" look from the reference.

### Numbered tips: command chip on "one / two / three" (user's pick, 2026-12-14)
When the user counts tips/tricks/steps out loud ("number one is…", "number two…"), show a **command chip** on
each number word: the **dark-grey rounded card from prototype #4** (Emil Kowalski / aiforui.dev style;
user, 2026-12-14: the chip stays grey even though the captions are black blocks; `--style ink` = a black block) with mono text
`$ /tip-1 emil-kowalski-skill [1/3]`: the tip's name in kebab-case, the count on the right. It fades up out of
a blur (0.35 s, ease-out quint), types the command at 35 ms a letter with a block caret, holds ~3 s, then
blur-fades out. Centered horizontally, just under the captions.
- Make one clip per tip, all the same width (`--width-chars` = the longest command):
  `.venv/bin/python tools/tip_chip.py "/tip-1 emil-kowalski-skill" "[1/3]" projects/<name>/media/chip1.mov --width-chars 26`
- Place each with a `clips` entry on the number word: `{"file": "media/chip1.mov", "at_word": 32, "x": 0, "y": 1040}`
  (y = card top - 60; 1040 puts the card right under seam captions at y=960. For bottom-third captions at
  y=1280 use y ≈ 1360.)
- Use the same Geist/mono look and blur-in motion for any other callout; no pops or bounces. No SFX on the chip
  unless asked.

### Website mentions: screen-recording popup
When the user says to show a website, record a real browser loading it and scrolling
(`tools/record_site.py`) and pop it over the video as a rounded card with a soft shadow.
- Desktop layout by default (1280x800 at 2x), shown ~980 px wide, centered around y=760 so captions stay visible.
  Use `--mobile` for sites that look better on a phone layout (then show ~620 px wide).
- It shows from the word where they name the site until the sentence ends (`at_word` / `until_word`).
- SFX: `cigg/Clicks/Click - Pen 01` (offset -0.04, vol 1.4) on entry. No exit sound unless asked.
- Hard cut in and out. No slide, zoom or spin in.
- Cookie banners are declined automatically in a warm-up pass so they never show up in the take. Promo popups
  ("Not now", "No thanks", "Close") get closed too.
- When the user says "wait for the page to load", record with `--loaded` (the take starts on the fully loaded page).
  Otherwise skip a half-loaded start with `media_start` on the overlay.
- When the user lists several examples ("Apple, Linear, ElevenLabs, Figma"), show a still of each **as it's spoken**,
  one quick cut per name in the same spot, with a soft `tick` (vol 0.6). On Refero, find a style page with
  `https://refero.design/styles/search?query=<name>`, take a `--still`, and crop to the title and preview card.
- User-supplied media URLs (like a Refero video link) are downloaded into `projects/<name>/media/`. Trim the dark
  intro with `media_start`.

### Before / after
When the user says "before and after": show the **before** (screenshot or recording) as a popup with a `before` label,
then the **after** with an `after` label. Each gets a sound: `cigg/Clicks/Click - Pen 01` (1.4) for before, `cigg/Clicks/Click - Snap 01` (1.6) for after.
Same size and position for both so it reads as a comparison. Screenshots: `record_site.py <url> out.png --still`,
or files the user provides in `projects/<name>/media/`.

### Dead air and mistakes
- Pauses longer than `cuts.max_gap` (0.35 s) between words are removed automatically, keeping 0.08 s before and
  0.12 s after each word so it doesn't sound clipped.
- **Zero dead air, gazi (Gazi Jarin) pacing (user preference, 2026-12-16, from `projects/design-library`):** words
  come one right after the next, slightly overlapping, with no pause or room noise between them, except a deliberate
  beat to show something (`keep_times`). Use
  `"silence_mode": "rms", "silence_db": -36, "silence_min": 0.08, "max_gap": 2.0, "pad_before": 0.03, "pad_after": 0.05,
  "overlap": 0.08, "drop_quiet": true, "cut_breaths": true`.
  Why: ffmpeg's `silencedetect` is peak-based, so room-noise spikes split real pauses into pieces too short to cut
  (the old `-30` setting left 0.1-0.2 s of room tone at most cuts). `"rms"` finds pauses on 20 ms RMS loudness. Set
  `silence_db` ~5 dB above the room's noise floor (check the 50th percentile of the RMS levels). `max_gap` 2.0 lets the
  audio decide where to cut instead of Whisper's word ends, and in rms mode each piece runs on until the audio really
  drops below `silence_db` (max 0.25 s), so word tails ("screens", "instead") aren't clipped. `overlap` crossfades
  each phrase into the tail of the last word (video stays a hard cut).
  Verify: transcribe the final and check that every word is there, and look for quiet runs over 0.1 s inside the kept
  pieces (anything 0.1 s or under is just the space inside words).
  Older projects (`projects/buffer`) used peak mode: `"silence_db": -30, "silence_min": 0.12, "pad_before": 0.04,
  "pad_after": 0.07, "overlap": 0.06`, `max_gap` 0.35.
- Whisper can merge a re-said hook into one stretched word (e.g. `your` lasting 2 s). If a word runs long, check the
  audio levels there and re-transcribe that stretch alone.
- Flubs, retakes and filler words: the user will tell you (timestamp or words). Cut them with `cuts.remove_words`
  (word-index ranges from the transcript) or `cuts.remove_times` (source seconds).
- `project.py transcript` flags likely retakes (the same phrase said twice) and fillers. **Suggest** these cuts,
  don't make them silently. When there's a retake, the *last* take is usually the keeper.
- If the user says something on camera like "cut that" or "let me redo that", that's a cue: cut from the start of
  the flubbed sentence through the cue.

### Intro (first ~2 seconds): modeled on the gazi reference
Reference: https://www.youtube.com/shorts/J0D2HsWEk8Q ("a note on big tech", @gazi). What it does:
- Words of the hook appear **one or two at a time, scattered around the frame** (not in the caption spot), each
  appearing exactly when it's spoken, building up the sentence. Small bold white caps for most words.
- **One hero word**, large. **Our pick (user-approved): `Bricolage Condensed` (ExtraBold, condensed) in plain white `#FFFFFF`,
  size ~250, uppercase.** Small build-up words: `TikTok Sans Heavy` white caps, size 62, outline 4. (Gazi uses acid green
  `#B8FF3C` in an odd display font; the user rejected pink and chose white.)
- Through the body of the video, a key phrase is sometimes set in **yellow italic serif** ("free food", "approval",
  "it's a feature", "try again?") stacked with plain white words.
- Screenshots pop up on a plain **black** background with the caption underneath (`"bg": "black"`).
- A soft music bed runs under the whole video (about 20 dB under the voice). SFX are sparse and quiet. They
  accent a moment and are never constant.
- In our edits: put the intro words in `texts` and hide the normal captions for that stretch (`captions.hide`).

### Keep it human (anti-"AI edit" rules)
- **No** 3D, particles, glows, gradient sweeps, auto zoom-punches on every sentence, emoji rain, progress bars,
  "subscribe" animations or whoosh-on-every-cut. Only add those when the user asks.
- Default transition is a **hard cut**. The only allowed micro-motion is `"anim": "pop"` on a text item (80 ms)
  and only when asked.
- SFX: at most one per visual event (popup, before/after, intro hit, screen switch, zoom). Clearly audible over the voice
  (user); volumes per sound below.
- **SFX kit = the Cigg Free SFX Pack, for every format (user, 2026-12-19).** Use only these sounds from now on, in
  the standard edit, `/half-split` and `/split-screen`. Copied into `assets/sfx/cigg/<Category>/` with the original
  file names (source: `/Volumes/Samsung SSD/Code/VideoEdittingPlayground/Cigg Free SFX Pack/`). Reference them
  by path without `.wav`: `"name": "cigg/Whooshes/Whoosh - Swipe Screen - Fast"`. Categories: Clicks (Mouse, Pen,
  Snap, Keyboard, Lighter Flick), Extras (Pop 01, Fingers Snap, Page Flip, Ping, Bells), Whooshes, Transitions,
  Impacts, Risers, Mechanical Elements.
  - **Mapping = the "clicks" set (user's pick on `projects/hallmark`, 2026-12-19, out of 4 versions: whooshes,
    clicks, cinematic, paper/mechanical). No whooshes by default.** Screen/segment switch or popup entry → alternate
    `Clicks/Click - Pen 01` (offset -0.04, vol 1.4) and `Extras/Fingers - Snap 01` (vol 1.3); zoom-in / logo /
    naming the product → `Clicks/Click - Mouse` (1.8); a second zoom or accent → `Clicks/Click - Keyboard 01`
    (2.0); CTA ("comment link") → `Clicks/Click - Snap 01` (1.6; the user preferred it over `Extras/Ping Middle`).
    Before → `Click - Pen 01`, after → `Click - Snap 01`. Quick list stills alternate `Click - Pen 01` and
    `Fingers - Snap 01`. Template: `projects/hallmark/half.json` (`sfx`); the other three sets are in
    `projects/hallmark/sfx_variants.py` if the user asks for something bigger.
  - These clicks are short (0.1–0.3 s) and get buried under the voice at 0.8–1.1, hence the higher volumes.
    Check each hit: render once with `"sfx": []` and compare the two mixes at every SFX time (the difference
    should be within ~5 dB of the voice level, about -15 to -20 dB on a -14 LUFS final).
  - Whooshes peak late: set `offset` to minus the peak time so the peak lands on the cut (Swipe 0.18 s, Smooth
    0.33 s, Whip 0.50 s). Clicks and pops peak at ~0.01 s, no offset.
  - Impacts, Risers, Transitions and Mechanical Elements are loud and long (2–12 s, mean up to -12 dB): only for a
    deliberate big moment, vol ≤ 0.5. Never a whoosh on every cut of the face; only where the picture changes.
- Older kits (projects before 2026-12-19, don't use for new edits): gazi clicks/pops in `assets/sfx/gazi/`
  (`"gazi/gazi_03"`; design-short mapping: intro words 01, 03, hero 04; before 02; after 05; website popups 06).
- `assets/sfx/variants/` (19 clicks, pops, shutters; `_menu.m4a` announces each number).
  Reference as `"variants/04_pen_click"`. Regenerate with `tools/sfx_variants.py`. The synthesized kit in `assets/sfx/` (pop,
  click, whoosh, ding…) is the fallback.
- To pull SFX from another reference: `yt-dlp` it, `python -m demucs -n htdemucs` on the clip, find transients in
  the `drums` stem, and cut each hit with a short fade.
- Keep the speaker's face visible when you can. Popups sit in the upper-middle and leave the caption area clear.

## Toolchain
Setup on a fresh clone: `uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt && .venv/bin/python -m playwright install chromium` (needs Homebrew `ffmpeg` and `yt-dlp`).

- `ffmpeg` (with libass) does all compositing. Python 3.12 venv at `.venv/` (`mlx-whisper`, `playwright` +
  Chromium, `pillow`, `numpy`, `fonttools`). `yt-dlp` for downloading references the user links.
- Whisper model: `mlx-community/whisper-large-v3-turbo`, runs locally on Apple Silicon. The prompt keeps fillers (um/uh).
- Fonts in `assets/fonts/` (all OFL): Geist Caption (Geist 500, captions), Plex Mono Chip (IBM Plex Mono 500,
  tip chips), TikTok Sans Caption (700), TikTok Sans Heavy (900), Instrument Serif Italic, Rubik Glitch,
  Syne Display, Montserrat Caption (fallback).
- HyperFrames skills are available for when the user explicitly wants designed motion graphics. Don't use them
  for the standard edit.

Always run the tools with `.venv/bin/python` from the repo root.

## Workflow

1. **New project:** put the raw video in `raw/`, then `.venv/bin/python tools/project.py new <name> raw/<video>.mp4` creates `projects/<name>/`
   (`words.json`, `edit.json`, `media/`, `renders/`) and prints a numbered transcript.
2. **Read the transcript with the user's notes.** Fix misheard words (`captions.overrides`), plan the cuts, and
   find the word indices for each website, before/after or intro cue.
3. **Gather media:** `tools/record_site.py <url> projects/<name>/media/<x>.mp4` (or `--still` for a PNG).
   Check one frame of every recording before you use it.
4. **Edit `projects/<name>/edit.json`** (schema below). Everything is data, so re-renders are cheap and repeatable.
5. **Preview:** `.venv/bin/python tools/render.py <name> --preview` writes a 540x960 preview plus a contact sheet
   in `renders/` (takes a few seconds). Review it yourself before showing the user:
   `tools/frames.py <video> <out.jpg> <t1> <t2> ...` tiles stills at exact times. Check every popup, the intro and
   a few captions. Look for captions covering the face, popups covering captions, wrong words, or cuts mid-word.
6. **Final:** `.venv/bin/python tools/render.py <name>` writes the full-quality H.264 file (CRF 17, AAC 192k,
   loudness-normalized to -14 LUFS) to `Final/<name>.mp4`.
7. Iterate with the user. When they settle on a preference, **update this file** so the formula sticks.

## edit.json schema
```jsonc
{
  "source": "/abs/path/raw.mp4",
  "words": "words.json",
  "output": "/abs/path/Final/<name>.mp4",
  "cuts": { "max_gap": 0.35, "pad_before": 0.08, "pad_after": 0.12,
            "remove_words": [[12, 18]],        // inclusive word-index ranges to delete
            "remove_times": [[30.2, 31.0]],    // source seconds to delete
            "cut_silences": true, "silence_db": -35,  // also cut real audio silences > max_gap (Whisper hides pauses inside stretched words)
            "silence_min": 0.12,               // min silence length to cut (default max_gap)
            "silence_mode": "rms",             // detect pauses on RMS loudness (default: ffmpeg peak silencedetect)
            "overlap": 0.06,                   // audio crossfade at each cut (J-cut), video stays hard
            "drop_quiet": true, "drop_quiet_db": -25,  // drop kept pieces with no speech (room-tone blips)
            "cut_breaths": true,               // cut in-breaths: unvoiced, -42..-24 dB (breath_db), 1.2-3.8 kHz hiss, >= 0.15 s (breath_min)
            "keep_times": [[2.0, 2.6]] },      // source ranges whose pauses must NOT be cut (a deliberate beat)
  "captions": { "enabled": true, "max_words": 3, "case": "as_spoken" /* | lower | upper */,
                "overrides": { "18": "Claude" },   // word index -> replacement text ("" hides the word)
                "emphasis": [42],                   // word indices drawn in yellow serif italic
                "hide": [{ "start": 0, "until_word": 6 }] },  // no captions here (e.g. intro)
  "caption_style": { "font": "Geist Caption", "size": 66, "box": "#000000", "box_pad": 16, "y": 1280 },
                                                    // overrides of CAPTION_STYLE in render.py; "box" = ink-block captions
  "clips": [ { "file": "media/chip1.mov", "at_word": 32, "x": 0, "y": 1040 } ],
                                                    // transparent .mov overlays (tip chips, pop-ups), top-left x/y;
                                                    // until_word/duration holds the last frame until then
  "texts": [ { "text": "LET ME", "at_word": 0, "until_word": 6, "x": 760, "y": 520, "size": 64,
               "font": "TikTok Sans Heavy", "color": "#FFFFFF", "outline": 0, "italic": false, "anim": null } ],
  "overlays": [ { "file": "media/site.mp4", "at_word": 20, "until_word": 26,
                  "w": 980, "x": 540, "y": 760, "radius": 34, "shadow": true,
                  "bg": null /* | "black" | "dim" */, "label": null /* "before" / "after" */,
                  "media_start": 0, "speed": 1.0, "audio_vol": 0, "sfx": "click", "sfx_out": null, "sfx_vol": 1.0 } ],
  "sfx": [ { "name": "whoosh", "at_word": 4, "offset": -0.1, "vol": 0.7 } ],
  "music": { "file": "lofi.mp3", "vol": 0.08, "start": 0, "fade_in": 0.3, "fade_out": 1.0 },  // or null; files in assets/music/
  "voice_fx": true   // gentle highpass + compression on the voice
}
```
Timing: `at_word` / `until_word` anchor to spoken words, so they stay synced when cuts change. Use them over raw
seconds. `start` / `end` / `duration` are seconds in the **edited** timeline. `offset` / `end_offset` nudge in seconds.

## Folder layout
- `raw/`: raw recordings the user drops in (git-ignored). `Final/`: delivered renders (mp4s git-ignored; thumbnails tracked).
- `projects/<name>/`: per-video edit data, media, previews and `build/` (generated; safe to delete).
- `assets/fonts`, `assets/sfx`, `assets/music`: shared assets. `tools/`: the pipeline. `projects/_test/`: pipeline smoke test.

## Gotchas
- `render.py` runs ffmpeg from `projects/<name>/build/` with relative paths for the ASS file and fonts, because ffmpeg
  filter args break on special characters in paths (the repo used to live under `Photos:Videos`, and the SSD name has a
  space). Keep it that way.
- `source`/`output` in edit.json are relative to the repo root (`raw/…`, `Final/…`), so the repo can move.
- libass can't pick weights from variable fonts. Use the static instances in `assets/fonts/` (made with fontTools).
  To add a weight, instance it the same way and give it a unique family name.
- Whisper word timings can run long over a pause or end early. If a cut clips a word, raise `pad_after` or nudge
  with `remove_times`.
- Don't copy SFX or music from reference videos (copyright). Recreate the feel with our kit or with tracks the user supplies.

## Thumbnail / cover
Modeled on a reference the user sent (creator below, screenshot above, white-box text on top). 1080x1920 PNG saved to
`Final/<name>_thumbnail.png`.
- **Background = the video's first frame (0:00)**, pushed down ~330 px so the head sits just under the screenshot. The
  gap at the top is filled with the wall's own color (median of the top rows, ignoring the red decor, with light
  noise) and faded into the real frame over 150 px. Don't use a mirrored or blurred fill: it smears the red decor.
- Text at the top (y ≈ 170): black `TikTok Sans Caption` ~56 px on **ONE white box holding all lines** (never one box per line; padding 28x16, radius
  12), the title on **one line** (wide box, up to ~1000 px; shrink the font from 60 px until it fits), centered. The text is small, like TikTok's classic text style, not a big headline.
- Under the text with a clear **~80 px gap** (title y ≈ 200, frame pushed down ~370 px): one image from the video (e.g. the Linear "after" frame), **~730 px wide, square
  corners, no shadow**, ending just above the hair.
- Keep text and face inside the middle 1080x1440 (Instagram's 3:4 grid crop). No emojis, arrows or glow.
