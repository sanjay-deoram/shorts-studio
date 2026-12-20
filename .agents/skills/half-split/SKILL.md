---
name: half-split
description: Make a half/half short for phones — the screen recording fills the top half, the creator's talking-head camera fills the bottom half, and TikTok-style captions sit on the seam in the middle. Built for "with vs without" demos (e.g. a website designed without a skill, then with it) from a separate camera file and a separate, unsynced screen recording. Use when the user invokes /half-split or asks for the half-screen / "me on the bottom, screen on top" format. A SEPARATE style from the standard shorts-studio edit and from /split-screen; never apply it to normal edits.
---

# Half/half short (screen top, face bottom, captions on the seam)

**Keep this isolated.** Own tool (`tools/half_render.py`), own config (`projects/<name>/half.json`). Don't touch
`tools/render.py`, `edit.json` or the standard .agents/standard-edit.md rules for it. First made on `projects/taste-skill`
(2026-12-04).

What carries over from the standard edit (same code; half_render imports `Timeline` and `build_ass` from render.py):
- **Zero dead air** cut settings (silence -30 dB, 0.12 s min, pads 0.04/0.07, overlap 0.06, drop_quiet,
  cut_breaths). Verify with `ffmpeg -i Final/<name>.mp4 -af silencedetect=n=-30dB:d=0.1 -f null -`
  (one ~0.10 s blip between words is fine).
- **Captions (2026-12-14): ink blocks**, white Geist on a solid black block, same as .agents/standard-edit.md:
  `"caption_style": {"y": 960, "font": "Geist Caption", "size": 66, "color": "#FFFFFF", "box": "#000000", "box_pad": 16}`.
  **Numbered tips** ("number one / two / three") get the command chip from .agents/standard-edit.md (`tools/tip_chip.py`,
  `clips` entry at `"y": 1040`, centered under the seam captions). Template: `projects/emil-skill/half.json`.
  Extra images that "pop onto the screen" over the top card go in `clips` too (3-frame scale-in .mov held with
  `until_word`; see `projects/emil-skill/make_refpops.py`).
- Older projects: TikTok Sans Caption 80, white with black outline, 3 words max, no punctuation, hard cuts,
  `overrides` for mishearings ("Cloud" → "Claude", "scales" → "skills"). Position: **y = 960**, the seam
  between the two halves. **All lowercase** (user preference, 2026-12-04): `"case": "lower"` plus overrides
  turning "I", "I'm", "I'll", "I'd" into lowercase (render.py's "lower" keeps a capital I).
- half_render snaps a word whose Whisper start falls inside a removed pause to where the kept audio begins,
  so it isn't dropped from the captions. Still list the rendered captions
  (`grep ^Dialogue build/captions.ass | sed 's/.*}//'`) against the transcript: words in a cut-up retake
  can still go missing. Fix those with `overrides` (and `breaks`), or correct the word's times in `words.json`.
- Retakes: keep the last complete take. Flubs and "no, let me redo that" cues get cut.

Keep music, gazi intro words and popups off unless requested.

## Default look for new half-split edits — Bklit Ink

Use the approved Bklit Ink cut as the starting point unless the user asks for a different style.
See `projects/bklit-ink/half.json` and the four cursor specs in `projects/bklit-ink/media/`.
These are timing references. Record the new site and fit the effects to the new narration.
Leave existing edits and the other video formats unchanged.

- Keep the top screen in a frosted card over blurred Tahoe Light. Keep the lower camera steady,
  with two or three lowercase words in white Geist on a black block at the seam.
- Use 02 Ink throughout, around 27 CSS px on tight views and 31 on wider ones.
- By default, use E Trail on deliberate glides, D Spotlight on a small hover target or number,
  and F Punch In for a detail during a scroll. Use a Recordly whole-window punch for the
  site name or main reveal. Skip a treatment when its matching moment is absent.
- Give each move room to settle. Avoid stacking zooms. Check phone-size frames at each landing
  for clipped text, obscured tooltips and cursor alignment. Sync the Hallmark CIGG cues below.

## Default sound effects for every half-split edit

Start each new half-split video with the approved Riser 7 under the opening narration.
Use `{"name":"u_1pruylktlg-riser-7-130957.mp3","start":0,"vol":0.7}` once.
The new project template includes it. Keep it when adding the CIGG cues, and add it to older
templates when making a new edit. The swell peaks around 1.9 s. Keep the voice clear and
let the tail fade naturally. Skip it if the user requests a different opening or no effects.


Use the original Hallmark CIGG sounds approved on Bklit. Reference mix: `projects/bklit-ink/half.json`.
Add the relevant cues to each new project's `sfx` array. Names below are relative to `assets/sfx/`.
Volumes are linear gains for half_render, before final loudness normalization.

| Moment | name | vol | Timing |
| --- | --- | ---: | --- |
| Screen or demo change | `cigg/Clicks/Click - Pen 01` | 1.4 | 0.04 s before cut |
| Major reveal or alternate cut | `cigg/Extras/Fingers - Snap 01` | 1.3 | On reveal |
| Cursor press or logo zoom | `cigg/Clicks/Click - Mouse` | 1.8 | On press or zoom landing |
| Detail zoom or number emphasis | `cigg/Clicks/Click - Keyboard 01` | 2.0 | On emphasis |
| Comment keyword or closing CTA | `cigg/Clicks/Click - Snap 01` | 1.6 | On keyword |

Choose distinct moments, about seven cues for a 16–22 s demo. Skip absent events and avoid stacking
sounds on a single cut. Prefer `{"name":"cigg/Clicks/Click - Pen 01","at_word":11,"offset":-0.04,"vol":1.4}`
with the actual word index, or use `start` in edited seconds for a precise cursor press. Recheck sync after cuts.
Keep speech clear and check the finished mix near -14 LUFS without clipping. Don't substitute the generic
pop, tick, bubble, ding or whoosh set by default. Honor requests for silent edits or a different palette.

## Standing defaults: always do these without being asked (user, 2026-12-09)
"You know the drill" means all of this. The user should never have to repeat it:
- **Remove every silence** (zero-dead-air settings above), **overlap the cuts** (`overlap` 0.06 crossfade, so each
  phrase starts right on the tail of the last: "sounds like I'm immediately talking"), **cut breaths and gasps**
  (`cut_breaths`, plus `drop_quiet`).
- **Flubs: listen for the user's own cue words** and cut from the start of the flubbed sentence through the cue:
  "scratch that", "screw that", "sorry", "forget what I just said", "let me redo that", "I messed up", "again".
  Also cut stammered restarts ("now let's go ahead, now let's go ahead") and keep the last complete take. Use
  `project.py`-style retake hints that `half_render.py new` prints. On impeccable: `[19,54]` (two false starts),
  `[94,103]`, `[138,145]` ("look a lot more better / look scratch that"), `[167,175]` ("description scratch that").
- **No screen recording given? Record it yourself.** When the user gives URLs (often `localhost:<port>` dev servers
  for "without" / "with the skill"), record each with `tools/cursor_zoom.py` (below), lined up to the words that
  talk about it. Every segment gets its own `"file"` and `"speed": 1`; `half.json`'s `screen` can point at any one.
- **The "without" and "with" sites scroll the FULL page, hero to footer** (user, 2026-12-09: "users need to see
  how it looks"). One steady scroll per segment: `"scroll": [{"t": 1.6, "to": <segment end - 0.3>, "y": "bottom",
  "ease": "cruise"}]` (constant speed, short ease in/out). Do the headline zoom first (~1.5 s), then scroll;
  later zooms happen *while* scrolling, never by stopping the scroll.
- **When the user names the skill, show the skill's own website** (e.g. https://impeccable.style/) live: zoom on its
  logo/name, scroll, and later click its install/CTA button when they say "apply the skill", and its GitHub stars
  when they say "link in the comments".
- **Subtle Cap/Recordly cursor animations on every screen segment** (below): the 02 Ink cursor that glides, eased
  zoom-ins (1.3-2.0x) on what is being talked about, follow-the-cursor camera, click press + ripple. Subtle: one
  zoom per sentence at most, zoomed out again while scrolling.
- Before the final: re-transcribe the preview and read it, list the captions, check frames at every segment start.

## Saved cursor and motion library

For new half-split recordings and stills, set `"cursor_style": "ink"` in every cursor spec.
02 Ink is the dark arrow with a white edge. Start at 27–31 CSS px and check it at phone size.
Older specs without a style keep Classic. Preview the choices in `projects/cursor-preview/index.html`.
Use the following effects in `tools/cursor_zoom.py` or `tools/zoom_still.py`. Pick the effect that
clarifies the action. Times are seconds from the start of the screen clip. Each effect fades in and out
inside its interval. Example fields for a clip with an existing cursor path and camera:

```json
{
  "cursor_style": "ink",
  "cursor_px": 28,
  "cursor_effects": [
    {"type": "trail", "t": 0.1, "to": 0.95},
    {"type": "spotlight", "t": 1.6, "to": 2.6, "radius": 185, "fade": 0.2},
    {"type": "punch", "t": 3.1, "to": 5.4, "zoom": 1.56, "fade": 0.55}
  ]
}
```

- **D Spotlight** dims the area around the moving tip. Increase radius in CSS px for large targets.
  Fade out before a tooltip opens so its text stays bright.
- **E Trail** draws a short violet dotted tail on a glide. End before the press.
- **F Punch In** eases to an absolute zoom, holds, then returns to the base camera.
  It targets the pointer at the end of the entrance or an explicit `"at": [x, y]` in viewport CSS px.

### Recordly top panel

Reference: [Recordly hero](https://recordly.dev/assets/recordly-hero-updated-hud.mp4?v=source-redacted),
especially 27.5–29 s. Establish the whole window, let the cursor lead, ease the window toward
the control, hold through the action and ease back. Keep the lower camera and seam captions fixed.
For a whole-window punch, add this field to a card-style `screen_segments` item in `half.json`:

```json
"card_punch": {"t": 0.25, "to": 3.5, "at": [0.72, 0.2], "zoom": 1.5, "fade": 0.65}
```

Times are local to the edited segment. The normalized anchor runs from [0,0] at the top left
to [1,1] at the bottom right of the panel. The wallpaper and rounded window move together.
Use this instead of a simultaneous F or camera zoom. Keep the frame still while instructions are being read.

## Cap/Recordly-style cursor zoom on LIVE pages: `tools/cursor_zoom.py` (2026-12-09)
`zoom_still.py` works on a still; `cursor_zoom.py` does the same on a live take, so hover effects, scroll-triggered
reveals and page animations play for real. One JSON spec per clip (`projects/<name>/media/<clip>.json`):
```
.venv/bin/python tools/cursor_zoom.py record projects/<name>/media/w4002.json            # live take -> w4002.take/
.venv/bin/python tools/cursor_zoom.py render projects/<name>/media/w4002.json projects/<name>/media/w4002.mp4
```
Spec keys (see the tool's docstring): `url`, `viewport` `[1100, 860]` (fills the card), `duration` (segment
length + ~0.3 s), `boxes` (CSS selectors, page coords), `manual_boxes` (`[x, y, w, h]` read off a 2x still for things
with no selector), `scroll` (`{"t", "to", "y"}` eases scrollY), `cursor` (`{"t", "to", "at": [x, y] | box, "ax",
"ay"}`, viewport px), `clicks` (drawn only; `real_clicks: true` clicks for real), `camera` (`{"t", "to", "zoom",
"at": "cursor" | box | [x, y]}`), `follow_lag` 0.22. Templates: `projects/impeccable/media/*.json`
(`imp_intro` logo zoom + scroll, `imp_apply` click Install, `imp_outro` GitHub stars, `w4000`/`w4002` page
scroll with zooms on the headline / animations / features).

Timing: build `half.json` cuts first, then print each kept word's edited time (`Timeline.map(word.start)`, see
`render()` in half_render) and put the zoom/click keys on the words ("typography" → zoom on the h1, "apply" →
click). Get section offsets with a quick Playwright `getBoundingClientRect()` pass so scroll targets land on the
section being named ("even the features" → scrolled to `#features`).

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
repo page, glide the Ink cursor to the repo title and zoom in as the skill's name is spoken, then pan/zoom to the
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
  "caption_style": { "y": 960, "font": "Geist Caption", "size": 66, "color": "#FFFFFF", "box": "#000000", "box_pad": 16 },
  "screen_segments": [
    { "note": "hook", "pieces": [[0.5, 6]], "crop": [1016, 620, 1500, 1333] },
    { "note": "prompt", "at_word": 45, "pieces": [[49, 54]], "crop": [1016, 620, 1500, 1333] },
    { "note": "without", "at_word": 96, "pieces": [[62, 65], [86, 92]], "crop": [450, 80, 2100, 1867] },
    { "note": "with (slow re-recorded scroll)", "at_word": 137, "file": "media/tessmere_scroll.mp4", "speed": 1.0 }
  ],
  "texts": [], "sfx": [{"name":"u_1pruylktlg-riser-7-130957.mp3","start":0,"vol":0.7}, {"name":"cigg/Clicks/Click - Pen 01","at_word":45,"offset":-0.04,"vol":1.4}], "music": null
}
```
