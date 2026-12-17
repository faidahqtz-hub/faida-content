---
name: cinematic-motion-graphics
description: >-
  Turn a topic or script into a premium vertical (9:16) cinematic motion-graphics
  reel entirely from code. Any agent that can (a) generate images and (b) run
  Python + ffmpeg can follow this skill. Produces multi-scene reels with AI hero
  images, depth-parallax camera moves (background removal cutout), kinetic
  typography with a library of text effects, light sweeps, film grain, vignette,
  sparkles and flash-cut transitions. GPU-free and deterministic — ideal for
  Arena AI, OpenCode, Claude Code, Codex sandboxes.
---

# Cinematic Motion-Graphics Reel (code-driven)

This skill makes "quote / story" style reels: an AI-generated hero image with
cinematic kinetic typography that moves, with real depth parallax. It is **not**
tied to any one brand — supply your own copy, colors, and images.

## What you produce
- Vertical **1080×1920, 30fps** H.264 MP4
- **Multiple scenes**, each image on screen **3–4 seconds** (hard cap 5s)
- Per-scene: two-tier headline (thin serif word + heavy sans word), animated
- **Depth parallax**: the subject is cut out and pans faster than the background
- Cinematic finish: Ken Burns, light sweep, grain, vignette, sparkles, flash cuts

## Pipeline (2 stages)

### STAGE 1 — Make the hero images (your image tool)
Generate one 9:16 image **per scene**, cohesive palette, subject centered with
**empty space in the top third** for the headline. Prompt pattern:

> "Vertical 9:16 cinematic [subject], [palette] palette, dramatic top-left key
> light, long soft shadows, faint film grain, subtle dark vignette, premium
> moody aesthetic, no text, generous empty space at top for a headline,
> photoreal render quality."

Tips for a cohesive set: keep the **same lighting, palette, wall/background,
and render style** across all scene images. 2–4 scenes = a 10–14s reel.

### STAGE 2 — Animate with code (`engine/motionfx.py`)
1. **Environment** (once):
   ```bash
   pip install pillow numpy "rembg[cpu]" onnxruntime   # rembg only needed for parallax
   # ffmpeg: use a system ffmpeg, or a static binary; set FFMPEG_BIN to its path
   export FFMPEG_BIN=/path/to/ffmpeg
   ```
2. **Write a spec JSON** (see format below) pointing at your hero images.
3. **Render**:
   ```bash
   python engine/motionfx.py my_spec.json out.mp4
   ```
   First run downloads the rembg u2net model (~170MB) once. Cutouts are cached
   next to each hero as `<hero>.cutout.png`.
4. **Compress** (optional, for sharing):
   ```bash
   ffmpeg -i out.mp4 -crf 23 -preset slow -pix_fmt yuv420p out_final.mp4
   ```

## Spec format
```json
{
  "brand": "YOURBRAND",            // bottom watermark (optional)
  "ghost_word": "FOCUS",           // giant faint background word
  "accent": [226, 178, 74],        // RGB of highlight / bold-word color
  "parallax": true,                // depth cutout on/off
  "scenes": [
    {
      "hero": "images/scene1.png", // 9:16 image for this scene
      "thin": "pressure makes",    // thin serif-italic tier
      "bold": "DIAMONDS",          // heavy sans tier (accent colored)
      "thin_fx": "slide",          // effect for the thin line
      "bold_fx": "pop",            // effect for the bold line
      "dur": 3.3,                  // seconds (clamped 2.5–5.0)
      "y": 300,                    // headline vertical center (px)
      "thin_size": 76,
      "bold_size": 150,            // auto-shrinks if it would clip
      "accent_bold": true,         // paint bold line in accent color
      "sparkles": 4,
      "text_stroke": [12, 10, 16], // optional dark outline for legibility
      "text_stroke_width": 5,
      "kb_start": 1.10, "kb_end": 1.20,   // Ken Burns zoom range
      "pan": [0.015, -0.02]        // parallax pan [x, y]
    }
  ]
}
```

## Text-effect library (`thin_fx` / `bold_fx`)
| name | look |
|---|---|
| `rise` | word mask + spring rise (default, safe) |
| `cascade` | per-letter staggered drop-in |
| `typewriter` | characters type left→right with caret |
| `blur_in` | gaussian blur → sharp + fade in |
| `pop` | scale overshoot (ease-out-back) |
| `slide` | slide in from side with motion trail |
| `mask_wipe` | vertical reveal wipe |
| `glitch` | RGB-split jitter flash on entry |

Mix effects per scene for variety, but keep the **same accent color, fonts,
grain, and transition** across scenes so the set feels like one piece.

## Design rules (keep it cinematic)
- **Legibility first**: headlines live in the top third where the dark gradient
  sits. On light images, prefer `accent` = a saturated color, or enable a text
  stroke (see `text_stroke` in engine if you need max contrast).
- **Pacing**: 3–4s per scene. Hook in scene 1, payoff in the last scene.
- **One accent color** across the whole reel. One ghost word.
- **Consistency = the brand.** Same lighting + palette in every hero image.

## Fonts
Bundled in `fonts/`: Montserrat (900/700/600) for the heavy sans, Playfair
Display (italic/bold) for the elegant serif. Swap freely — update the paths at
the top of `motionfx.py`.

## Performance
- ~2.5 min for a 10s 1080p reel on CPU (grain + grade are the cost). Deterministic.
- To speed up drafts: lower `FPS` to 24, or render at 720×1280 then upscale.

## Troubleshooting
| Symptom | Fix |
|---|---|
| Text clipped at edges | It auto-shrinks; if still tight, lower `bold_size` or shorten copy. |
| Parallax looks flat | The cutout subject needs clear separation from bg; regenerate hero with a cleaner background, or set `parallax:false`. |
| rembg download fails | Pre-download the model, or run with `parallax:false`. |
| Gold text hard to read on light bg | Use a darker accent, or add the dark top gradient (already on), or enable stroke. |
| ffmpeg not found | Set `FFMPEG_BIN` env var to the binary path. |

## Upgrade path (if GPU/browser available)
See `docs/GITHUB_REFERENCES.md`. For richer 3D: depth models (MiDaS/ZoeDepth),
DepthFlow shaders, or a Remotion (React) pipeline for 60fps + audio sync.
