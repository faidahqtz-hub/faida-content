# GitHub References — Cinematic Code-Driven Motion Graphics

Curated repos & techniques that inform this skill. Kept here for the GitHub push
and for Arena AI / OpenCode reuse. (Researched Dec 2026.)

## A. Image → 2.5D parallax (depth motion)
The "cinematic depth" look (foreground subject moves faster than background).

| Repo | What it does | How we use it |
|---|---|---|
| [BrokenSource/DepthFlow](https://github.com/BrokenSource/DepthFlow) | Images → 3D parallax videos using depth maps. GPU-accelerated shaders. | Reference for the camera/depth math. Heavy (needs GPU); we implement a lightweight CPU version. |
| [provos/parallax-maker](https://github.com/provos/parallax-maker) | 2D → 2.5D: depth (MiDaS/ZoeDepth) + segmentation + inpainting. | Blueprint for layered depth separation. |
| [longweekendlabs/parallax-studio](https://github.com/longweekendlabs/parallax-studio) | Still → looping 2.5D parallax, fully local, MIT. | Local-first approach we mirror. |

**Our lightweight method:** cut out the subject (rembg), inpaint/blur the
background plate, then move foreground and background at different pan/zoom
rates = convincing depth with no GPU.

## B. Background removal / cutout
| Repo | Notes |
|---|---|
| [danielgatis/rembg](https://github.com/danielgatis/rembg) | U²-Net based, CLI + Python + offline. MIT. Models: `u2net` (general), `isnet-general-use` (sharper), `u2netp` (fast). |

Usage: `rembg i input.png output.png` or Python `remove(img)`. Returns RGBA
with alpha. We use it to split subject from background for parallax.

## C. Kinetic typography / text effects
| Source | Technique takeaways |
|---|---|
| [github topics/motion-graphics](https://github.com/topics/motion-graphics) | "Film styles as code" — each style = a prompt + a code-rendered demo. Validates our spec-driven approach. |
| [github topics/text-animations](https://github.com/topics/text-animations) | Granularity: line / word / **character**. Apply mask, blur, clip-path, stagger. |
| [varg.ai kinetic-typography](https://varg.ai/how-to/skills/iart-kinetic-typography) | Per-character stagger reveals with blur + clip. Drives our new effect library. |

**Text-effect primitives we implemented** (character/word granularity):
- `rise` — word mask + spring rise (baseline)
- `cascade` — per-letter staggered drop-in
- `typewriter` — characters appear left→right
- `blur_in` — gaussian blur → sharp + fade
- `pop` — scale overshoot per word (ease-out-back)
- `slide` — slide in from side with motion trail
- `mask_wipe` — vertical/horizontal reveal wipe
- `glitch` — RGB-split jitter flash on entrance

## D. Cinematic finish (grade, grain, light)
Standard colorist techniques ported to code:
- **Ken Burns** — slow zoom + pan (classic doc move)
- **Light sweep** — diagonal soft band travelling across frame
- **Film grain** — per-frame noise, cycled from a bank
- **Vignette** — radial darkening for focus
- **Flash cut** — white burst between scenes (fast-paced reels)
- **Bloom** — soft glow on highlights (adds to accent words)

## E. Why CPU/Pillow+ffmpeg instead of Remotion/WebGL
- **Portable:** runs in any sandbox (Arena AI, OpenCode, CI) with no GPU/browser.
- **Deterministic:** same spec → same video, every time.
- **Agent-friendly:** a spec JSON is easy for another agent to author.
- Remotion (React/WebGL) and DepthFlow (shaders) give richer 3D but need a
  browser or GPU — documented as the "heavy upgrade path".

## Full upgrade path (if GPU/browser available later)
1. **Depth model** (MiDaS/ZoeDepth) for true per-pixel depth instead of 2-layer cutout.
2. **Remotion** React pipeline for 60fps + complex easing + audio sync.
3. **DepthFlow** shaders for photoreal 3D camera moves.
