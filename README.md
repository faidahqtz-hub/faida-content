# faida-content

Content production tooling.

## [cinematic-motion-graphics](cinematic-motion-graphics/)

Code-driven cinematic motion-graphics reels. AI hero images in, premium vertical
(9:16) kinetic-typography video out — with depth parallax, multi-scene pacing,
and a library of text effects. GPU-free, deterministic, and packaged as a skill
any image-capable coding agent can follow.

```bash
pip install pillow numpy "rembg[cpu]" onnxruntime
python cinematic-motion-graphics/engine/motionfx.py \
  cinematic-motion-graphics/examples/spec_altraware.json out.mp4
```

See [the skill](cinematic-motion-graphics/SKILL.md) to start, or
[the technical walkthrough](cinematic-motion-graphics/docs/HOW_THIS_WAS_BUILT.md)
for how it was built.
