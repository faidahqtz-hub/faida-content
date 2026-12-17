#!/usr/bin/env python3
"""
motionfx2.py — Cinematic code-driven motion-graphics reel engine (v2, GPU-free).

Upgrades over v1:
  - MULTI-IMAGE scenes: cycle several hero images, each 3-4s (<=5s enforced)
  - DEPTH PARALLAX via rembg cutout: foreground subject pans faster than bg
  - TEXT EFFECTS LIBRARY: rise, cascade, typewriter, blur_in, pop, slide,
    mask_wipe, glitch  (word or character granularity)
  - VECTORIZED grade/vignette/grain (numpy) => ~5x faster than v1
  - White-flash scene cuts, light sweep, sparkles, bloom on accent words
  - Spec-driven: one JSON authored by any agent -> deterministic MP4

Dependencies: Pillow, numpy, (rembg optional for cutout), ffmpeg binary.
Usage: python motionfx2.py spec.json out.mp4
"""
import os, sys, math, json, subprocess, random, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BASE = os.path.dirname(os.path.abspath(__file__))
# fonts may sit next to the engine (dev) or one level up (packaged skill)
FONTS = os.path.join(BASE, "fonts")
if not os.path.isdir(FONTS):
    FONTS = os.path.join(os.path.dirname(BASE), "fonts")
_PKG = os.path.dirname(BASE)  # skill root
FFMPEG = os.environ.get("FFMPEG_BIN", "/tmp/ffmpeg-7.0.2-amd64-static/ffmpeg")
PYBIN = sys.executable

W, H = 1080, 1920
FPS = 30

F_SERIF_IT = os.path.join(FONTS, "PlayfairDisplay-Italic.ttf")
F_SERIF_BD = os.path.join(FONTS, "PlayfairDisplay-Bold.ttf")
F_SANS_900 = os.path.join(FONTS, "Montserrat-900.ttf")
F_SANS_700 = os.path.join(FONTS, "Montserrat-700.ttf")
F_SANS_600 = os.path.join(FONTS, "Montserrat-600.ttf")

_font_cache = {}
def font(path, size):
    k = (path, size)
    if k not in _font_cache:
        _font_cache[k] = ImageFont.truetype(path, size)
    return _font_cache[k]

# ---------- easing ----------
def clamp(x, a=0.0, b=1.0): return a if x < a else (b if x > b else x)
def ease_out_cubic(t): return 1 - (1 - t) ** 3
def ease_in_cubic(t): return t ** 3
def ease_in_out(t): return 0.5*(1-math.cos(math.pi*clamp(t)))
def ease_out_back(t, s=1.70158):
    t = clamp(t); t -= 1
    return 1 + (s + 1) * t**3 + s * t**2
def seg(t, a, b):
    if b <= a: return 1.0 if t >= b else 0.0
    return clamp((t - a) / (b - a))

# ---------- vectorized grade assets (built once) ----------
def _vignette(strength=0.42):
    yy, xx = np.ogrid[:H, :W]
    d = np.sqrt(((xx-W/2)/(W*0.62))**2 + ((yy-H/2)/(H*0.62))**2)
    v = np.clip(d, 0, 1)**2
    return (v*strength)[..., None]  # HxWx1 float 0..~0.42
VIGN = _vignette()

def _topbot_grade():
    yy = np.arange(H)[:, None]
    top = np.clip(150 - yy*0.55, 0, None)
    bot = np.where(yy > H*0.6, np.clip((yy-H*0.6)/H*180, 0, None), 0)
    a = np.clip((top+bot)/255, 0, 0.72)
    a = np.repeat(a, W, axis=1)[..., None]  # HxWx1
    return a
GRADE_A = _topbot_grade()
GRADE_COL = np.array([8, 10, 14], np.float32)

def _grain_bank(n=12, inten=12):
    rng = np.random.default_rng(7)
    bank = []
    for _ in range(n):
        g = rng.integers(-inten, inten+1, (H//2, W//2), dtype=np.int16)
        g = np.repeat(np.repeat(g, 2, 0), 2, 1)[:H, :W]
        bank.append(g[..., None].astype(np.int16))
    return bank
GRAIN = _grain_bank()

# ---------- image fit ----------
def cover(img, w=W, h=H):
    iw, ih = img.size
    s = max(w/iw, h/ih)
    img = img.resize((int(iw*s)+2, int(ih*s)+2), Image.LANCZOS)
    iw, ih = img.size
    return img.crop(((iw-w)//2, (ih-h)//2, (iw-w)//2+w, (ih-h)//2+h))

def kb_crop(img_big, scale, panx, pany):
    """img_big already covers WxH*maxscale; return WxH crop with zoom+pan."""
    bw, bh = img_big.size
    cw, ch = int(W*scale), int(H*scale)
    # resize to needed scale from base cover (base is WxH) -> use fresh resize
    im = img_big.resize((cw, ch), Image.LANCZOS)
    px = int(clamp((cw-W)*(0.5+panx), 0, cw-W))
    py = int(clamp((ch-H)*(0.5+pany), 0, ch-H))
    return im.crop((px, py, px+W, py+H))

# ---------- light sweep (built per few frames) ----------
def light_sweep(t):
    layer = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(layer)
    band = int(W*0.5)
    cx = int(-band + (W+band)*((t*0.8) % 1.0))
    for i in range(-band, band, 8):
        a = int(85*math.exp(-((i)/(band*0.33))**2))
        d.line([(cx+i, 0), (cx+i-int(H*0.4), H)], fill=a, width=9)
    layer = layer.filter(ImageFilter.GaussianBlur(28))
    out = Image.new("RGBA", (W, H), (255, 255, 248, 0))
    out.putalpha(layer)
    return out

def sparkles(draw, t, pts):
    for (bx, by, ph, sc) in pts:
        a = 0.5+0.5*math.sin(2*math.pi*(t*1.2+ph))
        r = int(11*sc*(0.6+0.4*a)); al = int(220*a)
        draw.line([(bx-r, by), (bx+r, by)], fill=(255,255,255,al), width=2)
        draw.line([(bx, by-r), (bx, by+r)], fill=(255,255,255,al), width=2)
        r2 = int(r*0.5)
        draw.line([(bx-r2, by-r2), (bx+r2, by+r2)], fill=(255,255,255,int(al*0.6)), width=1)
        draw.line([(bx-r2, by+r2), (bx+r2, by-r2)], fill=(255,255,255,int(al*0.6)), width=1)

def ghost_word(base, word, t):
    f = font(F_SANS_900, 440)
    layer = Image.new("RGBA", (W, H), (0,0,0,0))
    d = ImageDraw.Draw(layer)
    bb = d.textbbox((0,0), word, font=f)
    x = (W-(bb[2]-bb[0]))//2
    y = int(H*0.12)+int(26*math.sin(t*math.pi))
    d.text((x, y), word, font=f, fill=(255,255,255,20))
    base.alpha_composite(layer)

def watermark(base, name):
    if not name: return
    f = font(F_SANS_600, 30)
    d = ImageDraw.Draw(base)
    x = W//2; y = H-96
    # tracked, centered
    tracking = 3
    tw = sum((d.textbbox((0,0),ch,font=f)[2]-d.textbbox((0,0),ch,font=f)[0])+tracking for ch in name)-tracking
    cx = x - tw//2
    for ch in name:
        d.text((cx, y), ch, font=f, fill=(255,255,255,150))
        cx += (d.textbbox((0,0),ch,font=f)[2]-d.textbbox((0,0),ch,font=f)[0])+tracking

# ================= TEXT EFFECTS LIBRARY =================
# Each effect draws a single text string onto a transparent WxH layer given a
# local progress p (0..1), base position, font, color. Returns RGBA layer.

def _measure(d, s, f, tracking=0):
    w = 0; h = 0
    for ch in s:
        bb = d.textbbox((0,0), ch, font=f)
        w += (bb[2]-bb[0]) + tracking; h = max(h, bb[3]-bb[1])
    return (max(0, w-tracking) if tracking else d.textbbox((0,0),s,font=f)[2]-d.textbbox((0,0),s,font=f)[0]), h

def _fit_font(d, s, path, size, max_w):
    f = font(path, size)
    w,_ = _measure(d, s, f)
    while size > 28 and w > max_w:
        size -= 3; f = font(path, size); w,_ = _measure(d, s, f)
    return f, size

def fx_rise(p, text, cx, cy, f, col, shadow=True):
    L = Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(L)
    pe = ease_out_back(p); a = int(255*clamp(p))
    w,h = _measure(d, text, f); x = cx-w//2; y = cy-h//2+int(40*(1-clamp(p)))
    if shadow:
        sh = Image.new("RGBA",(W,H),(0,0,0,0)); ImageDraw.Draw(sh).text((x+4,y+5),text,font=f,fill=(0,0,0,int(120*clamp(p))))
        L.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
    d.text((x,y), text, font=f, fill=col+(a,))
    return L

def fx_cascade(p, text, cx, cy, f, col):
    """Per-letter staggered drop-in."""
    L = Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(L)
    w,h = _measure(d, text, f); x0 = cx-w//2; y0 = cy-h//2
    n = max(1,len(text)); x=x0
    for i,ch in enumerate(text):
        a0 = i/n*0.6; lp = clamp(seg(p, a0, a0+0.4))
        pe = ease_out_back(lp)
        dy = int(-60*(1-pe)); a = int(255*lp)
        d.text((x, y0+dy), ch, font=f, fill=col+(a,))
        x += d.textbbox((0,0),ch,font=f)[2]-d.textbbox((0,0),ch,font=f)[0]
    return L

def fx_typewriter(p, text, cx, cy, f, col, caret=True):
    L = Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(L)
    w,h = _measure(d, text, f); x0 = cx-w//2; y0 = cy-h//2
    nshow = int(round(len(text)*clamp(p)))
    sub = text[:nshow]
    d.text((x0,y0), sub, font=f, fill=col+(255,))
    if caret and p < 1 and int(p*20)%2==0:
        sw,_ = _measure(d, sub, f)
        d.rectangle([x0+sw+4, y0, x0+sw+10, y0+h], fill=col+(255,))
    return L

def fx_blur_in(p, text, cx, cy, f, col):
    L = Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(L)
    w,h = _measure(d, text, f); x=cx-w//2; y=cy-h//2
    a = int(255*clamp(p))
    d.text((x,y), text, font=f, fill=col+(a,))
    blur = 18*(1-ease_out_cubic(p))
    if blur > 0.5:
        L = L.filter(ImageFilter.GaussianBlur(blur))
    return L

def fx_pop(p, text, cx, cy, f, col):
    """Scale overshoot: render then scale layer."""
    L = Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(L)
    w,h = _measure(d, text, f)
    d.text(((W-w)//2,(H-h)//2), text, font=f, fill=col+(int(255*clamp(p)),))
    sc = 0.6 + 0.4*ease_out_back(p)
    nw,nh = int(W*sc), int(H*sc)
    L2 = L.resize((nw,nh), Image.LANCZOS)
    out = Image.new("RGBA",(W,H),(0,0,0,0))
    out.alpha_composite(L2, ((W-nw)//2 + (cx-W//2), (H-nh)//2 + (cy-H//2)))
    return out

def fx_slide(p, text, cx, cy, f, col, frm="left"):
    L = Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(L)
    w,h = _measure(d, text, f)
    off = int((1-ease_out_cubic(p)) * (W*0.5))
    if frm=="left": dx=-off
    else: dx=off
    x=cx-w//2+dx; y=cy-h//2
    # motion trail
    for k in range(3,0,-1):
        if p<1:
            d.text((x-dx*0.15*k, y), text, font=f, fill=col+(int(40*clamp(p)),))
    d.text((x,y), text, font=f, fill=col+(int(255*clamp(p)),))
    return L

def fx_mask_wipe(p, text, cx, cy, f, col, direction="up"):
    L = Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(L)
    w,h = _measure(d, text, f); x=cx-w//2; y=cy-h//2
    d.text((x,y), text, font=f, fill=col+(255,))
    m = Image.new("L",(W,H),0); md=ImageDraw.Draw(m)
    pe = ease_in_out(p)
    if direction=="up":
        cut = int(y+h - (h+20)*pe); md.rectangle([0,cut,W,H], fill=255)
    else:
        cut = int(x - 10 + (w+20)*pe); md.rectangle([0,0,cut,H], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(6))
    L.putalpha(Image.composite(L.getchannel("A"), Image.new("L",(W,H),0), m))
    return L

def fx_glitch(p, text, cx, cy, f, col):
    base = fx_rise(min(1,p*1.2), text, cx, cy, f, col, shadow=False)
    if p >= 1: return base
    arr = np.array(base)
    sh = int((1-p)* random.randint(6,18))
    out = arr.copy()
    out[..., 0] = np.roll(arr[..., 0], sh, axis=1)   # R shift
    out[..., 2] = np.roll(arr[..., 2], -sh, axis=1)  # B shift
    return Image.fromarray(out, "RGBA")

EFFECTS = {
    "rise": fx_rise, "cascade": fx_cascade, "typewriter": fx_typewriter,
    "blur_in": fx_blur_in, "pop": fx_pop, "slide": fx_slide,
    "mask_wipe": fx_mask_wipe, "glitch": fx_glitch,
}

def _stroke_from_alpha(sub, stroke_col, width=4):
    """Build an outline layer from a text sublayer's alpha (max-contrast legibility)."""
    a = sub.getchannel("A")
    dil = a.filter(ImageFilter.MaxFilter(size=width*2+1))
    outline = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    solid = Image.new("RGBA", (W, H), tuple(stroke_col)+(255,))
    outline = Image.composite(solid, outline, dil)
    return outline

def draw_text_line(layer, text, cx, cy, fontpath, size, col, effect, p, max_w,
                   stroke=None, stroke_width=4):
    d = ImageDraw.Draw(layer)
    f, size = _fit_font(d, text, fontpath, size, max_w)
    fn = EFFECTS.get(effect, fx_rise)
    sub = fn(p, text, cx, cy, f, col)
    if stroke is not None and p > 0.02:
        try:
            layer.alpha_composite(_stroke_from_alpha(sub, stroke, stroke_width))
        except Exception:
            pass
    layer.alpha_composite(sub)

# ================= CUTOUT (depth parallax) =================
def get_cutout(hero_path):
    """Return RGBA subject cutout (cached next to the hero)."""
    cache = hero_path + ".cutout.png"
    if os.path.exists(cache):
        return Image.open(cache).convert("RGBA")
    try:
        from rembg import remove, new_session
        sess = new_session("u2net")
        img = Image.open(hero_path).convert("RGBA")
        out = remove(img, session=sess)
        out.save(cache)
        return out.convert("RGBA")
    except Exception as e:
        sys.stderr.write(f"[cutout] skipped ({e})\n")
        return None

# ================= VECTORIZED FRAME GRADE =================
def apply_grade(frame_rgb, fidx):
    arr = frame_rgb.astype(np.float32)
    # top/bottom dark gradient
    arr = arr*(1-GRADE_A) + GRADE_COL*GRADE_A
    # vignette
    arr = arr*(1-VIGN)
    # grain
    arr = arr + GRAIN[fidx % len(GRAIN)]
    return np.clip(arr, 0, 255).astype(np.uint8)

# ================= SCENE COMPOSITION =================
def build_scene_backgrounds(scene, hero_rgb, cutout, parallax):
    """Pre-resize base plates once per scene for speed."""
    scene["_bg_base"] = cover(hero_rgb)       # WxH RGB
    if parallax and cutout is not None:
        cut = cover(cutout.convert("RGBA"))
        scene["_fg"] = cut
        # background plate: blur the hole a bit (cheap inpaint feel)
        bg = scene["_bg_base"].filter(ImageFilter.GaussianBlur(2))
        scene["_bg_plate"] = bg
    else:
        scene["_fg"] = None
        scene["_bg_plate"] = scene["_bg_base"]

def compose(scene, t_local, t_global, fidx, accent, brand, ghost, parallax):
    kb_s = scene.get("kb_start", 1.08); kb_e = scene.get("kb_end", 1.18)
    scale = kb_s + (kb_e-kb_s)*ease_out_cubic(t_local)
    panx = scene.get("pan",[0,-0.03])[0]*t_local
    pany = scene.get("pan",[0,-0.03])[1]*t_local

    if parallax and scene.get("_fg") is not None:
        # background moves slower, foreground faster -> depth
        bg = kb_crop(scene["_bg_plate"].convert("RGB"), scale*0.98, panx*0.4, pany*0.4).convert("RGBA")
        fg_scale = scale*1.04
        fg = scene["_fg"]
        bw, bh = int(W*fg_scale), int(H*fg_scale)
        fgr = fg.resize((bw, bh), Image.LANCZOS)
        fx = int(clamp((bw-W)*(0.5+panx*1.3),0,bw-W)); fy = int(clamp((bh-H)*(0.5+pany*1.3),0,bh-H))
        fgc = fgr.crop((fx,fy,fx+W,fy+H))
        frame = bg
        frame.alpha_composite(fgc)
    else:
        frame = kb_crop(scene["_bg_base"].convert("RGB"), scale, panx, pany).convert("RGBA")

    ghost_word(frame, ghost, t_local)
    frame = Image.alpha_composite(frame, light_sweep(t_global*0.6))

    # text layers
    tl = Image.new("RGBA",(W,H),(0,0,0,0))
    margin = int(W*0.08); max_w = W-2*margin
    y = scene.get("y", int(H*0.28))
    thin = scene.get("thin",""); bold = scene.get("bold","")
    tcol = tuple(scene.get("text_color",[245,247,250]))
    thin_fx = scene.get("thin_fx","rise"); bold_fx = scene.get("bold_fx","rise")
    thin_sz = scene.get("thin_size",74); bold_sz = scene.get("bold_size",140)
    stroke = scene.get("text_stroke")          # e.g. [10,10,14] for dark outline
    stroke_w = scene.get("text_stroke_width", 4)
    if thin:
        p = seg(t_local, 0.08, 0.5)
        draw_text_line(tl, thin, W//2, y-bold_sz//2-thin_sz//2-10, F_SERIF_IT, thin_sz, tcol, thin_fx, p, max_w, stroke, stroke_w)
    if bold:
        p = seg(t_local, 0.22, 0.85)
        col = tuple(accent) if scene.get("accent_bold", True) else tcol
        draw_text_line(tl, bold, W//2, y, F_SANS_900, bold_sz, col, bold_fx, p, max_w, stroke, stroke_w)
    frame.alpha_composite(tl)

    # sparkles
    spk = Image.new("RGBA",(W,H),(0,0,0,0))
    sparkles(ImageDraw.Draw(spk), t_global, scene["_pts"])
    frame.alpha_composite(spk)

    watermark(frame, brand)

    out = apply_grade(np.array(frame.convert("RGB")), fidx)
    return Image.fromarray(out, "RGB")

# ================= RENDER =================
def render(spec_path, out_mp4):
    spec = json.load(open(spec_path))
    SPEC_DIR = os.path.dirname(os.path.abspath(spec_path))
    def _resolve(p):
        if os.path.isabs(p):
            return p
        for base in (SPEC_DIR, _PKG, BASE):
            cand = os.path.join(base, p)
            if os.path.exists(cand):
                return cand
        return os.path.join(SPEC_DIR, p)
    accent = spec.get("accent",[226,178,74]); brand = spec.get("brand","")
    ghost = spec.get("ghost_word", (brand.upper() if brand else "FOCUS"))
    parallax = spec.get("parallax", True)
    scenes = spec["scenes"]
    rng = random.Random(42)

    # load heroes + cutouts
    hero_cache = {}
    for sc in scenes:
        hp = _resolve(sc["hero"])
        if hp not in hero_cache:
            rgb = Image.open(hp).convert("RGB")
            cut = get_cutout(hp) if parallax else None
            hero_cache[hp] = (rgb, cut)
        rgb, cut = hero_cache[hp]
        # clamp duration 3-5s
        sc["dur"] = float(clamp(sc.get("dur",3.5), 2.5, 5.0))
        sc["_pts"] = [(rng.randint(int(W*0.12),int(W*0.88)), rng.randint(int(H*0.10),int(H*0.42)),
                       rng.random(), 0.7+rng.random()*0.8) for _ in range(sc.get("sparkles",3))]
        build_scene_backgrounds(sc, rgb, cut, parallax)

    frames_dir = os.environ.get("MOTIONFX_FRAMES") or os.path.join(tempfile.gettempdir(), "motionfx_frames")
    os.makedirs(frames_dir, exist_ok=True)
    for old in os.listdir(frames_dir): os.remove(os.path.join(frames_dir, old))

    total = sum(s["dur"] for s in scenes)
    fidx = 0; tcur = 0.0
    flash = 5
    for si, sc in enumerate(scenes):
        nf = int(round(sc["dur"]*FPS))
        for k in range(nf):
            tl = k/max(1,nf-1)
            tg = (tcur + k/FPS)/total
            frame = compose(sc, tl, tg, fidx, accent, brand, ghost, parallax)
            # transitions
            if k < flash and si > 0:
                a = (1-k/flash)*0.8
                frame = Image.blend(frame, Image.new("RGB",(W,H),(255,255,255)), a)
            if k > nf-1-flash and si < len(scenes)-1:
                a = (1-(nf-1-k)/flash)*0.8
                frame = Image.blend(frame, Image.new("RGB",(W,H),(255,255,255)), a)
            if si==0 and fidx < 7:
                frame = Image.blend(Image.new("RGB",(W,H),(0,0,0)), frame, fidx/7)
            if si==len(scenes)-1 and k > nf-8:
                frame = Image.blend(frame, Image.new("RGB",(W,H),(0,0,0)), (k-(nf-8))/8*0.0)  # hold last
            frame.save(os.path.join(frames_dir, f"f{fidx:05d}.jpg"), quality=92)
            fidx += 1
        tcur += sc["dur"]

    cmd = [FFMPEG, "-y", "-framerate", str(FPS), "-i", os.path.join(frames_dir,"f%05d.jpg"),
           "-c:v","libx264","-pix_fmt","yuv420p","-crf","20","-preset","medium",
           "-movflags","+faststart", out_mp4]
    subprocess.run(cmd, check=True, capture_output=True)
    print(f"rendered {out_mp4} | scenes {len(scenes)} | frames {fidx} | dur {round(fidx/FPS,2)}s")

if __name__ == "__main__":
    render(sys.argv[1], sys.argv[2])
