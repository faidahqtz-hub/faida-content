# Cinematic Motion Graphics — code-driven reels

Turn a topic or script into a **premium vertical (9:16) cinematic motion-graphics reel** entirely from code.
AI generates the hero images; Python animates them into a finish-grade video with real depth parallax.

**GPU-free. Deterministic. Portable.** Runs in Arena AI, OpenCode, Claude Code, Codex, or any sandbox with Python + ffmpeg.

![demo](docs/media/demo_frames.jpg)

---

## What it makes

| | |
|---|---|
| Format | 1080×1920 vertical (9:16), 30 fps, H.264 MP4 |
| Structure | Multiple scenes, each image on screen **3–4 s** (hard cap 5 s) |
| Typography | Two-tier headline — thin serif italic + heavy sans, animated |
| Depth | Subject cut out with `rembg`; foreground pans faster than background |
| Finish | Ken Burns, light sweep, film grain, vignette, sparkles, white-flash cuts |

No GPU, no browser, no After Effects. One JSON spec in, one MP4 out.

---

## Quickstart

```bash
# 1. dependencies
pip install pillow numpy "rembg[cpu]" onnxruntime

# 2. ffmpeg (static binary needs no system install)
curl -sL -o ffmpeg.tar.xz https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz
tar xf ffmpeg.tar.xz && export FFMPEG_BIN="$PWD/$(ls -d ffmpeg-*static | head -1)/ffmpeg"

# 3. render the bundled example
python engine/motionfx.py examples/spec_altraware.json out.mp4
```

First run downloads the `rembg` u2net model (~170 MB) once and caches a cutout
next to each hero image. Expect ~2.5 min for a 10 s 1080p reel on CPU.

---

## Two-stage workflow

### Stage 1 — hero images (your image model)
One 9:16 image per scene, cohesive palette, subject centred, **top third left
empty** for the headline:

> *"Vertical 9:16 cinematic [subject], [palette] palette, dramatic top-left key
> light, long soft shadows, faint film grain, subtle dark vignette, premium moody
> aesthetic, no text, generous empty space at top for a headline, photoreal
> render quality."*

Keeping lighting, palette and background identical across scenes is what makes
the set read as one piece.

### Stage 2 — animate (this repo)
Write a spec, render.

---

## Spec format

```json
{
  "brand": "YOURBRAND",
  "ghost_word": "FOCUS",
  "accent": [226, 178, 74],
  "parallax": true,
  "scenes": [
    {
      "hero": "images/01.png",
      "thin": "pressure makes",
      "bold": "DIAMONDS",
      "thin_fx": "slide",
      "bold_fx": "pop",
      "dur": 3.3,
      "y": 300,
      "thin_size": 76,
      "bold_size": 150,
      "accent_bold": true,
      "sparkles": 4,
      "text_stroke": [12, 10, 16],
      "text_stroke_width": 5,
      "kb_start": 1.10,
      "kb_end": 1.20,
      "pan": [0.015, -0.02]
    }
  ]
}
```

`hero` paths resolve relative to the spec file. `dur` is clamped to 2.5–5.0 s.
`bold_size` auto-shrinks so the headline never clips the safe margin.

### Text effects (`thin_fx` / `bold_fx`)

| name | look |
|---|---|
| `rise` | mask + spring rise (default) |
| `cascade` | per-letter staggered drop-in |
| `typewriter` | types left→right with caret |
| `blur_in` | gaussian blur → sharp |
| `pop` | scale overshoot |
| `slide` | slide in with motion trail |
| `mask_wipe` | vertical reveal wipe |
| `glitch` | RGB-split jitter on entry |

### Legibility
Headlines sit in the top third where a dark gradient already helps. On lighter
images set `text_stroke` to a dark RGB to add an outline, or pick a more
saturated `accent`.

---

## Design rules

- **Pacing** — 3–4 s per scene. Hook in scene 1, payoff in the last.
- **One accent colour** for the whole reel, one `ghost_word`.
- **Consistency is the brand** — same lighting and palette in every hero image.
- **Legibility beats decoration** — check contrast on the lightest scene.

---

## Performance

~2.5 min for a 10 s 1080p reel on CPU; grain + grade dominate the cost. To draft
faster, render at 720×1280 first, or drop `FPS` to 24.

Frames are written to the system temp dir, so the repo tree stays clean.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| Text clipped at edges | It auto-shrinks; if still tight, lower `bold_size` or shorten copy |
| Parallax looks flat | Hero needs a clean subject/background split; regenerate the hero or set `parallax: false` |
| `rembg` download fails | Pre-download the model, or run with `parallax: false` |
| Gold text unreadable on a light scene | Add `text_stroke`, or use a darker accent |
| `ffmpeg` not found | Set `FFMPEG_BIN` to the binary path |

---

## Repo layout

```
engine/motionfx.py        the renderer
fonts/                    Montserrat 900/700/600 + Playfair Display
examples/spec_altraware.json
examples/images/          3 hero images used by the example
docs/GITHUB_REFERENCES.md   the research behind this
docs/HOW_THIS_WAS_BUILT.md  full technical walkthrough
SKILL.md                  agent-facing instructions
```

`SKILL.md` is the agent entry point — point Claude Code / OpenCode / Arena AI at
it and the agent can run the whole pipeline itself.

---

## Upgrade path

This is the CPU/Pillow tier: portable and deterministic, but 2-layer parallax
rather than true per-pixel depth, and no audio yet.

- **True depth** — MiDaS/ZoeDepth per-pixel depth maps
- **Richer 3D** — [DepthFlow](https://github.com/BrokenSource/DepthFlow) shaders
- **60 fps + audio sync** — a Remotion (React) pipeline

Details and links in [docs/GITHUB_REFERENCES.md](docs/GITHUB_REFERENCES.md).

---

## Licence

MIT. Bundled fonts are SIL Open Font Licence (Montserrat, Playfair Display).
