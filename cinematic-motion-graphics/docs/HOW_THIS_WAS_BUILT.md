# How This Was Built — Full Technical Walkthrough

A reproducible record of how the cinematic motion-graphics reel system was built
successfully, so it can be pushed to GitHub and reused in Arena AI / OpenCode /
Claude Code / Codex. Written for another agent or developer to follow end to end.

## 0. Goal
Recreate premium vertical "quote/story" reels (gold skull, Rolex, Elon, witch
style) **from code**: AI makes the hero images, code animates them into a
cinematic motion-graphics video. GPU-free, deterministic, portable.

## 1. Study the reference material
We downloaded 4 reference reels and probed them with ffprobe:
- All **720×1280 vertical (9:16)**, 25–60fps, 10–23s.
- Extracted frames evenly across each and built contact sheets.
- Identified the shared "motion DNA":
  two-tier kinetic typography (thin script word + heavy bold word),
  word/letter reveal + spring rise, giant ghosted brand word,
  slow Ken Burns push-in + parallax, diagonal light sweeps, ✦ sparkles,
  film grain, vignette, white-flash scene cuts, bottom watermark.

**Lesson:** always reverse-engineer the target before coding. ffprobe for specs,
frame sheets for motion.

## 2. Pick the architecture (and why)
We evaluated GitHub options (see `docs/GITHUB_REFERENCES.md`):
- Remotion (React/WebGL) — richest, but needs Node + headless browser render.
- DepthFlow / parallax-maker — true depth, but GPU/shader heavy.
- **Chosen: Python + Pillow + numpy + ffmpeg** — runs anywhere, deterministic,
  and a spec JSON is trivial for an agent to author. The heavy options are
  documented as an upgrade path.

## 3. Environment setup (exact)
```bash
pip install pillow numpy "rembg[cpu]" onnxruntime
# ffmpeg: static binary works with no system install:
#   https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz
export FFMPEG_BIN=/path/to/ffmpeg
```
Fonts: Montserrat 900/700/600 (heavy sans) + Playfair Display italic/bold
(elegant serif), fetched from the fontsource CDN mirror. Validate each with
`PIL.ImageFont.truetype` before use (some GitHub raw paths serve LFS pointers,
not real TTFs — the fontsource mirror is reliable).

## 4. Stage 1 — AI hero images
Used the image generation tool at 9:16, 2K. Key prompt rules:
- Subject centered, **top third left empty** for the headline.
- **Same lighting, palette, wall, render style** across all scene images so the
  set is cohesive (this consistency IS the brand look).
- "no text, photoreal render quality, dramatic top-left key light, film grain,
  vignette, premium moody aesthetic."

## 5. Stage 2 — The engine (`engine/motionfx.py`)
Built in layers, tested after each:

### 5a. Core motion (v1)
- Ken Burns: resize hero to `scale` (1.05→1.26) and crop with pan offset.
- Two-tier headline with word-by-word mask reveal + spring (ease-out-back).
- Ghost word, light sweep, sparkles, grain bank, vignette, watermark.
- White-flash transitions at scene boundaries; fade from black on open.
- Muxed JPEG frames → H.264 via ffmpeg.
- **Bug found & fixed:** long bold words clipped off-screen → added auto-fit that
  shrinks font until the line fits the safe width.

### 5b. Upgrades (v2 — current)
- **Vectorized grade**: the top/bottom dark gradient, vignette, and grain are
  precomputed numpy arrays applied in one pass (was per-pixel draw loops) →
  big speedup and cleaner look.
- **Multi-image scenes**: spec has a `scenes[]` array; each scene has its own
  hero image and duration (clamped 2.5–5.0s). 3 scenes ≈ 10s.
- **Depth parallax**: `rembg` (u2net) cuts the subject out once per hero
  (cached as `<hero>.cutout.png`). During compose, the background plate pans
  slower (0.4×) and the foreground cutout pans faster (1.3×) → real depth.
- **Text-effect library**: rise, cascade, typewriter, blur_in, pop, slide,
  mask_wipe, glitch — chosen per line via `thin_fx`/`bold_fx`.
- **Legibility stroke**: optional `text_stroke` builds an outline from the text
  layer's alpha (MaxFilter dilation) for max contrast on light images.

## 6. How to render
```bash
export FFMPEG_BIN=/path/to/ffmpeg
python engine/motionfx.py examples/spec_altraware.json out.mp4
ffmpeg -i out.mp4 -crf 23 -preset slow -pix_fmt yuv420p out_final.mp4   # compress
```
First run downloads the rembg model once (~170MB). ~2.5 min per 10s 1080p reel.

## 7. Verification method
After every render: extract 6 frames with ffmpeg, hstack into a contact sheet,
and visually inspect for clipping, contrast, parallax, and transitions. This
catches 90% of issues without watching the whole video.

## 8. Known limitations & honest notes
- CPU render is ~2.5 min/10s. Fine for batch, not real-time.
- 2-layer parallax (subject vs background) ≠ true per-pixel depth. For that, add
  a depth model (MiDaS/ZoeDepth) — documented in references.
- rembg edge quality depends on the hero having a clean subject/background
  separation. Busy backgrounds → softer masks.
- No audio yet. Add a music bed + whoosh/flash SFX timed to scene cuts (ffmpeg
  `-i music.mp3 -shortest`), a straightforward next step.

## 9. Repo layout for GitHub push
```
cinematic-motion-graphics/
  SKILL.md                 # the skill any agent follows
  engine/motionfx.py       # the renderer
  fonts/                   # bundled TTFs
  examples/spec_*.json     # sample specs
  docs/GITHUB_REFERENCES.md
  docs/HOW_THIS_WAS_BUILT.md (this file)
```
For Arena AI / OpenCode: point the agent at `SKILL.md`; it contains the full
environment setup, spec format, and render commands. The agent supplies its own
image-generation step for Stage 1.
