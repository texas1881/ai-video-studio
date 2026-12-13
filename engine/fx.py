"""Deterministic picture FX: transitions, camera impact, beat impulses and film looks.

Design rules
------------
- Pure numpy/OpenCV. No network, no external asset is required to run any effect.
- Every effect is a deterministic function of (frame index, spec, seed), so the same
  plan always produces the same motion. Only the H.264 encoder itself is allowed to
  be non-deterministic.
- Specs are plain JSON. A plan stays human-editable and diffable.
- Nothing here synthesises footage. Overlays are textures laid over the real decoded
  frame; they never invent scene content.
- Overlay specs that only exist for review (safe-area guides) are refused by
  ``validate_fx`` for a final render.
"""
import math
from functools import lru_cache

import cv2 as cv
import numpy as np

# Existing slide/dissolve kinds stay exactly as picture.transition implemented them.
LEGACY_KINDS = ("cut", "left", "right", "up", "down", "dissolve")

NEW_KINDS = (
    "whip",         # horizontal motion-blur pan
    "blur_morph",   # dissolve through defocus
    "mask_reveal",  # diagonal light-edge wipe
    "light_leak",   # warm optical wash
    "film_burn",    # orange/white emulsion burn
    "zoom_punch",   # scale punch through the cut
    "glitch",       # block displacement + RGB split + scanline
    "flash",        # exposure flash
    "shake",        # camera whip shake
)

TRANSITION_KINDS = LEGACY_KINDS + NEW_KINDS + ("slipstream",)

OVERLAY_KINDS = (
    "film_grain", "dust", "halftone", "light_leak", "vignette", "letterbox",
    "scanlines", "vhs", "chromatic", "bloom", "glitch_lines", "safe_area",
    "halation","edge_glow","wave","fisheye","sharpen","zoom_blur","particles","mirror","directional","prism","refraction",
)

IMPACT_KINDS = ("zoom", "shake", "flash", "pump")

TRANSITION_MAX_SECONDS = 2.0


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------
def ease(k):
    """Cosine ease used by every transition so motion feels continuous at both ends."""
    return 0.5 - 0.5 * math.cos(math.pi * min(1.0, max(0.0, k)))


def mix(a, b, k):
    if k <= 0:
        return a.copy()
    if k >= 1:
        return b.copy()
    return cv.addWeighted(a, 1 - k, b, k, 0)


@lru_cache(maxsize=2)
def grid(h, w):
    ys, xs = np.mgrid[0:h, 0:w]
    return xs.astype(np.float32), ys.astype(np.float32)


@lru_cache(maxsize=64)
def _stream(seed, size=96):
    return np.random.default_rng(int(seed) & 0xFFFFFFFF).standard_normal(size).astype(np.float32)


def snoise(seed, x, size=96):
    """Smooth pseudo-random sample at a continuous position; wraps so motion never ends."""
    t = _stream(seed, size)
    base = math.floor(x)
    f = x - base
    i = base % size
    a, b = float(t[i]), float(t[(i + 1) % size])
    s = f * f * (3 - 2 * f)
    return a + (b - a) * s


def zoom(image, scale):
    """Center crop zoom. scale >= 1 only: zooming out would need invented pixels."""
    if scale <= 1.0005:
        return image
    h, w = image.shape[:2]
    nh, nw = max(2, round(h * scale)), max(2, round(w * scale))
    im = cv.resize(image, (nw, nh), interpolation=cv.INTER_CUBIC)
    y0, x0 = (nh - h) // 2, (nw - w) // 2
    return im[y0:y0 + h, x0:x0 + w].copy()


def warp(image, scale=1.0, dx=0.0, dy=0.0, rot=0.0):
    """One affine pass: scale about centre, then translate and rotate."""
    if abs(scale - 1) < 1e-4 and abs(dx) < 1e-4 and abs(dy) < 1e-4 and abs(rot) < 1e-4:
        return image
    h, w = image.shape[:2]
    m = cv.getRotationMatrix2D((w / 2, h / 2), rot, scale)
    m[0, 2] += dx
    m[1, 2] += dy
    return cv.warpAffine(image, m, (w, h), flags=cv.INTER_LINEAR,
                         borderMode=cv.BORDER_REFLECT_101)


def _keys(t, keys):
    """Evaluate [[time 0..1, value], ...] with smoothstep between neighbours."""
    if not keys:
        raise ValueError("zoom keys required")
    pts = sorted((float(a), float(b)) for a, b in keys)
    if t <= pts[0][0]:
        return pts[0][1]
    if t >= pts[-1][0]:
        return pts[-1][1]
    for (a, va), (b, vb) in zip(pts, pts[1:]):
        if a <= t <= b:
            u = (t - a) / (b - a) if b > a else 0.0
            u = u * u * (3 - 2 * u)
            return va + (vb - va) * u
    return pts[-1][1]


# --------------------------------------------------------------------------
# transitions
# --------------------------------------------------------------------------
def _whip(a, b, k, direction=1):
    s = math.sin(math.pi * k)
    r = max(1, round(s * min(a.shape[:2]) * 0.10))
    dx = round(direction * s * min(a.shape[:2]) * .065)
    ra = cv.blur(a, (2 * r + 1, 1))
    rb = cv.blur(b, (2 * r + 1, 1))
    if dx:
        ra = warp(ra, dx=dx)
        rb = warp(rb, dx=-dx)
    return mix(ra, rb, ease(k))


def _blur_morph(a, b, k):
    s = math.sin(math.pi * k)
    r = max(0.6, s * min(a.shape[:2]) * 0.045)
    image=mix(a,b,ease(k))
    h,w=image.shape[:2]
    step=max(1,round(r/3))
    small=cv.resize(image,(w//step,h//step),interpolation=cv.INTER_AREA)
    return cv.resize(cv.GaussianBlur(small,(0,0),r/step),(w,h))


def _mask_reveal(a, b, k):
    h, w = a.shape[:2]
    x, y = grid(h, w)
    d = (x / w + y / h) * 0.5
    e = ease(k)
    edge = e * 1.24 - 0.12
    feather = 0.055
    m = np.clip((edge - d) / feather, 0.0, 1.0)[:, :, None]
    out = a * (1 - m) + b * m
    line = np.exp(-((d - edge) ** 2) / (2 * (feather * 0.32) ** 2))[:, :, None]
    glow = np.array([0.85, 0.55, 0.30], np.float32)  # BGR warm edge
    return np.clip(out + line * glow * 190, 0, 255).astype(np.uint8)


def _leak_field(h, w):
    x, y = grid(h, w)
    field = np.zeros((h, w), np.float32)
    for cx, cy, r, gain in ((0.18, 0.22, 0.75, 1.0), (0.86, 0.74, 0.6, 0.75),
                            (0.55, 0.05, 0.45, 0.5)):
        d = np.hypot(x / w - cx, y / h - cy) / r
        field += gain * np.exp(-(d ** 2) * 2.2)
    return np.clip(field, 0, 1.6)


def _light_leak(a, b, k):
    out = mix(a, b, ease(k))
    s = math.sin(math.pi * k)
    if s < 0.01:
        return out
    h, w = a.shape[:2]
    field = _leak_field(h, w)[:, :, None]
    tint = np.array([0.15, 0.55, 1.0], np.float32)  # BGR: warm orange wash
    # Capped gain: a leak should tint, not white out the frame (v004 measured 29% clip at peak).
    return np.clip(out + field * tint * (s * 95), 0, 255).astype(np.uint8)


def _film_burn(a, b, k):
    out = mix(a, b, ease(k))
    s = math.sin(math.pi * k)
    if s < 0.01:
        return out
    h, w = a.shape[:2]
    x, y = grid(h, w)
    # Emulsion blotches: two hot cores plus a hot edge.
    core = np.exp(-(((x / w - 0.42) ** 2) / 0.06 + ((y / h - 0.6) ** 2) / 0.12))
    edge = np.exp(-((x / w - 0.98) ** 2) / 0.02)
    field = np.clip(core * 1.2 + edge * 0.9, 0, 1.5)[:, :, None]
    burn = np.array([0.10, 0.62, 1.0], np.float32)  # BGR hot orange -> white
    rng = np.random.default_rng(0xB0A)
    speck = rng.random((max(1, h // 6), max(1, w // 6))).astype(np.float32)
    speck = cv.resize(speck, (w, h), interpolation=cv.INTER_LINEAR)
    out = out * (1 - 0.35 * s) + (field * burn + speck[:, :, None] * 0.35) * (s * 235)
    return np.clip(out, 0, 255).astype(np.uint8)


def _zoom_punch(a, b, k):
    e = ease(k)
    s = math.sin(math.pi * k)
    ra = zoom(a, 1 + 0.16 * e)
    rb = zoom(b, 1 + 0.16 * (1 - e))
    if s > 0.05:
        r = s * 4.0
        ra, rb = cv.GaussianBlur(ra, (0, 0), r), cv.GaussianBlur(rb, (0, 0), r)
    return mix(ra, rb, e)


def _glitch(a, b, k):
    out = mix(a, b, ease(k))
    amt = math.sin(math.pi * k)
    if amt < 0.02:
        return out
    h, w = out.shape[:2]
    rng = np.random.default_rng(0x611 + int(k * 997))
    for _ in range(7):
        bh = int(rng.integers(max(2, h // 60), max(3, h // 10)))
        y0 = int(rng.integers(0, max(1, h - bh)))
        dx = int(rng.integers(-max(1, w // 14), max(1, w // 14)) * amt)
        if dx:
            out[y0:y0 + bh] = np.roll(out[y0:y0 + bh], dx, axis=1)
    shift = max(1, round(amt * 9))
    out[:, :, 0] = np.roll(out[:, :, 0], shift, axis=1)
    out[:, :, 2] = np.roll(out[:, :, 2], -shift, axis=1)
    out[::3] = (out[::3] * (1 - 0.22 * amt)).astype(np.uint8)
    return out


def _flash(a, b, k):
    out = mix(a, b, ease(k))
    s = math.sin(math.pi * k) ** 0.7
    return cv.addWeighted(out, 1 - 0.32 * s, np.full_like(out, 255), 0.32 * s, 0)


def _shake(a, b, k):
    out = mix(a, b, ease(k))
    s = math.sin(math.pi * k)
    if s < 0.01:
        return out
    base = min(a.shape[:2])
    dx = snoise(11, k * 9) * s * base * 0.030
    dy = snoise(29, k * 9) * s * base * 0.030
    rot = snoise(47, k * 9) * s * 0.9
    return warp(out, dx=dx, dy=dy, rot=rot)


_TRANSITIONS = {
    "whip": _whip, "blur_morph": _blur_morph, "mask_reveal": _mask_reveal,
    "light_leak": _light_leak, "film_burn": _film_burn, "zoom_punch": _zoom_punch,
    "glitch": _glitch, "flash": _flash, "shake": _shake,
}


def transition(a, b, progress, kind, direction=1):
    """Dispatch for the non-legacy transition kinds (legacy stays in picture.py)."""
    if kind=="slipstream":
        import lens
        return lens.apply(a,b,ease(progress),direction=direction)
    fn = _TRANSITIONS.get(kind)
    if fn is None:
        raise ValueError(f"Unknown transition: {kind}")
    if a.shape != b.shape:
        raise ValueError("Transition frames must share a shape")
    if progress<=0 or progress>=1:
        return (a if progress<=0 else b).copy()
    if kind=="whip": return fn(a,b,float(progress),direction)
    return fn(a, b, float(progress))


# --------------------------------------------------------------------------
# camera (clip level) and impacts (plan level)
# --------------------------------------------------------------------------
def camera(image, spec, i, n, fps):
    """Clip-level shake / zoom. Applied to decoded frames, before any transition."""
    if not spec or n < 1:
        return image
    count=spec.get("motion_samples",1)
    if count>1:
        base={**spec,"motion_samples":1}
        acc=np.zeros_like(image,dtype=np.float32)
        for j in range(count):
            off=((j+.5)/count-.5)*spec.get("shutter",.5)
            acc+=camera(image,base,min(n-1,max(0,i+off)),n,fps)
        return cv.convertScaleAbs(acc,alpha=1/count)
    t = i / max(1, min(n, spec.get("duration",n)) - 1)
    t=min(1,t)
    scale, dx, dy, rot = 1.0, 0.0, 0.0, 0.0
    z = spec.get("zoom")
    if z:
        scale = float(_keys(t, z.get("keys") or [[0, 1], [1, 1]]))
        if not 1.0 <= scale <= 2.5:
            raise ValueError("camera.zoom scale must stay in 1.0..2.5 (no invented pixels)")
    sh = spec.get("shake")
    if sh:
        amount = float(sh.get("amount", 0.0))
        freq = float(sh.get("frequency", 10.0))
        if not 0.0 <= amount <= 0.12:
            raise ValueError("camera.shake amount must stay in 0..0.12 of the short edge")
        base = min(image.shape[:2])
        amount *= math.exp(-t*sh.get("damping",0))
        phase = i * freq / max(1, fps)+sh.get("phase",0)
        dx = snoise(int(sh.get("seed", 7)), phase) * amount * base
        dy = snoise(int(sh.get("seed", 7)) + 1013, phase) * amount * base
        rot = snoise(int(sh.get("seed", 7)) + 2027, phase) * amount * float(sh.get("rotation", 2.0))
        dx*=sh.get("x",1)
        dy*=sh.get("y",1)
    dx+=_keys(t,spec["pan_x"])*image.shape[1] if "pan_x" in spec else 0
    dy+=_keys(t,spec["pan_y"])*image.shape[0] if "pan_y" in spec else 0
    if "rotation" in spec: rot+=_keys(t,spec["rotation"])
    scale=max(scale,1+2*max(abs(dx)/image.shape[1],abs(dy)/image.shape[0])+abs(math.sin(math.radians(rot)))*max(image.shape[:2])/min(image.shape[:2]))
    if scale == 1.0 and dx == 0 and dy == 0 and rot == 0:
        return image
    return warp(image, scale=scale, dx=dx, dy=dy, rot=rot)


def impacts(image, plan, i, fps):
    """Plan-level beat impulses: zoom / shake / flash locked to musical frames."""
    specs = (plan.get("fx") or {}).get("impacts") or []
    if not specs:
        return image
    out = image
    for spec in specs:
        kind = spec.get("kind")
        if kind not in IMPACT_KINDS:
            raise ValueError(f"Unknown impact kind: {kind}")
        start = int(spec.get("frame", -1))
        dur = int(spec.get("duration", round(0.25 * fps)))
        if dur < 1:
            raise ValueError("impact duration must be >= 1 frame")
        age = i - start
        if age < 0 or age >= dur:
            continue
        t = age / dur
        amount = float(spec.get("amount", 0.05))
        if not 0 <= amount <= 0.6:
            raise ValueError("impact amount must stay in 0..0.6")
        decay = (1 - t) ** spec.get("decay",2)
        if kind in ("zoom", "pump"):
            out = warp(out, scale=1 + amount * decay)
        elif kind == "shake":
            base = min(out.shape[:2])
            out = warp(out,scale=1+amount*3*decay,
                       dx=snoise(17 + start, age * 0.9) * amount * base * decay,
                       dy=snoise(31 + start, age * 0.9) * amount * base * decay)
        elif kind == "flash":
            out = cv.addWeighted(out, 1 - amount * decay,
                                 np.full_like(out, 255), amount * decay, 0)
    return out


# --------------------------------------------------------------------------
# overlays (plan level, global frame index)
# --------------------------------------------------------------------------
@lru_cache(maxsize=4)
def _vignette(h, w):
    x, y = grid(h, w)
    d = np.hypot((x / w - 0.5) * 1.15, (y / h - 0.5) * 1.15)
    return np.clip((d - 0.34) / 0.42, 0, 1)[:, :, None].astype(np.float32)


@lru_cache(maxsize=4)
def _halftone_basis(h, w, cell):
    x, y = grid(h, w)
    a = math.radians(15.0)
    u = (x * math.cos(a) + y * math.sin(a)) / cell
    v = (-x * math.sin(a) + y * math.cos(a)) / cell
    return (np.sin(u * math.pi) * np.sin(v * math.pi)).astype(np.float32)


def _grain(image, amount, seed):
    if amount <= 0:
        return image
    h, w = image.shape[:2]
    rng = np.random.default_rng(seed)
    n = rng.standard_normal((max(2, h // 2), max(2, w // 2))).astype(np.float32)
    n = cv.resize(n, (w, h), interpolation=cv.INTER_LINEAR)
    lum = cv.cvtColor(image, cv.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    weight = (4 * lum * (1 - lum))[:, :, None] * 0.75 + 0.25
    return np.clip(image.astype(np.float32) + n[:, :, None] * weight * amount * 110,
                   0, 255).astype(np.uint8)


def _dust(image, amount, seed):
    if amount <= 0:
        return image
    # Copy first: the caller may still be holding this frame for a later transition.
    out = image.copy()
    rng = np.random.default_rng(seed)
    count = int(amount * 40)
    h, w = out.shape[:2]
    for _ in range(count):
        x, y = int(rng.integers(0, w)), int(rng.integers(0, h))
        r = int(rng.integers(1, 4))
        bright = rng.random() > 0.42
        colour = (245, 245, 240) if bright else (12, 12, 16)
        cv.circle(out, (x, y), r, colour, -1, lineType=cv.LINE_AA)
    # occasional emulsion hair
    if rng.random() < amount * 0.6:
        x = int(rng.integers(0, w))
        pts = np.array([[x + int(rng.integers(-8, 8)), 0],
                        [x + int(rng.integers(-8, 8)), h - 1]], np.int32)
        cv.polylines(out, [pts], False, (230, 228, 220), 1, lineType=cv.LINE_AA)
    return out


def _halftone(image, amount, seed, cell=7):
    if amount <= 0:
        return image
    h, w = image.shape[:2]
    basis = _halftone_basis(h, w, int(cell))
    lum = cv.cvtColor(image, cv.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    dots = (basis > (lum * 1.7 - 0.85)).astype(np.float32)[:, :, None]
    ink = np.array([16, 16, 18], np.float32)
    painted = image.astype(np.float32) * (1 - amount) + ink * (amount)
    return np.clip(painted * (1 - dots * amount) + image * (dots * amount),
                   0, 255).astype(np.uint8)


def _light_leak_overlay(image, amount, seed, i, fps):
    if amount <= 0:
        return image
    h, w = image.shape[:2]
    drift = 0.10 * math.sin(i * 2 * math.pi / max(1, fps * 4))
    x, y = grid(h, w)
    d = np.hypot(x / w - (0.15 + drift), y / h - (0.25 - drift * 0.5)) / 0.8
    field = np.exp(-(d ** 2) * 2.0)[:, :, None]
    tint = np.array([0.18, 0.58, 1.0], np.float32)
    return np.clip(image.astype(np.float32) + field * tint * amount * 150,
                   0, 255).astype(np.uint8)


def _scanlines(image, amount, seed):
    if amount <= 0:
        return image
    out = image.copy()
    out[::3] = (out[::3] * (1 - 0.35 * amount)).astype(np.uint8)
    return out


def _vhs(image, amount, seed, i):
    if amount <= 0:
        return image
    h, w = image.shape[:2]
    out = image
    # chroma separation
    shift = max(1, round(amount * 6))
    b, g, r = cv.split(out)
    out = cv.merge((np.roll(b, shift, axis=1), g, np.roll(r, -shift, axis=1)))
    # horizontal jitter band
    rng = np.random.default_rng(seed)
    if rng.random() < amount:
        y0 = int(rng.integers(0, h - 1))
        band = int(rng.integers(4, max(5, h // 25)))
        out[y0:y0 + band] = np.roll(out[y0:y0 + band], int(rng.integers(-14, 14)), axis=1)
    out = _grain(out, amount * 0.7, seed + 5)
    out = _scanlines(out, amount * 0.8, seed)
    return out


def _chromatic(image, amount, seed):
    if amount <= 0:
        return image
    h, w = image.shape[:2]
    x, _ = grid(h, w)
    dx = ((x / w) - 0.5) * amount * 14
    m = np.float32([[1, 0, 0], [0, 1, 0]])
    b, g, r = cv.split(image)
    b = cv.remap(b, (x + dx).astype(np.float32), grid(h, w)[1],
                 cv.INTER_LINEAR, borderMode=cv.BORDER_REFLECT_101)
    r = cv.remap(r, (x - dx).astype(np.float32), grid(h, w)[1],
                 cv.INTER_LINEAR, borderMode=cv.BORDER_REFLECT_101)
    del m
    return cv.merge((b, g, r))


def _bloom(image, amount, seed):
    if amount <= 0:
        return image
    lum = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
    hi = cv.threshold(lum, 205, 255, cv.THRESH_TOZERO)[1]
    glow = diffusion(hi)
    glow = cv.merge((glow, glow, glow)).astype(np.float32) / 255.0
    return np.clip(image.astype(np.float32) + glow * amount * 235, 0, 255).astype(np.uint8)


def _glitch_lines(image, amount, seed, i):
    if amount <= 0:
        return image
    h, w = image.shape[:2]
    out = image.copy()
    rng = np.random.default_rng(seed)
    for _ in range(max(1, int(amount * 5))):
        y0 = int(rng.integers(0, h - 1))
        bh = int(rng.integers(1, max(2, h // 90)))
        out[y0:y0 + bh] = np.roll(out[y0:y0 + bh], int(rng.integers(-w // 20, w // 20)), axis=1)
    if i % 7 == 0:
        out = _scanlines(out, amount * 0.6, seed)
    return out


def _letterbox(image, ratio, amount):
    """Add top/bottom bars to reach ``ratio``. Bars only apply when the frame is
    taller than the target and the result would still keep most of the picture."""
    if not amount:
        return image
    h, w = image.shape[:2]
    target = float(ratio)
    if not 1.0 <= target <= 4.0:
        raise ValueError("letterbox ratio must stay in 1.0..4.0")
    if w / h >= target:
        return image
    bars = round((h - w / target) / 2)
    if bars <= 0 or (h - 2 * bars) < 0.25 * h:
        return image
    out = image.copy()
    out[:bars] = 0
    out[h - bars:] = 0
    return out


def _safe_area(image, amount):
    """Review-only guides. validate_fx refuses this on a final render."""
    if not amount:
        return image
    out = image.copy()
    h, w = out.shape[:2]
    cv.rectangle(out, (round(w * 0.05), round(h * 0.05)),
                 (round(w * 0.95), round(h * 0.95)), (0, 255, 0), 2)
    cv.rectangle(out, (round(w * 0.10), round(h * 0.10)),
                 (round(w * 0.90), round(h * 0.90)), (0, 200, 255), 1)
    return out


def diffusion(src):
    h,w=src.shape[:2]
    small=cv.resize(src,(max(1,w//8),max(1,h//8)),interpolation=cv.INTER_AREA)
    return cv.resize(cv.GaussianBlur(small,(0,0),max(.6,min(h,w)*.00375)),(w,h))


def process(im,kind,k,i,fps,seed):
    h,w=im.shape[:2]
    if kind=="prism":
        import prism
        return prism.apply(im,k)
    if kind in ("halation","edge_glow"):
        l=cv.cvtColor(im,cv.COLOR_BGR2GRAY)
        high=cv.Canny(l,65,150) if kind=="edge_glow" else cv.subtract(l,150)
        tint=(1.4,1.2,.65) if kind=="edge_glow" else (.15,.62,2.5)
        return cv.add(im,(diffusion(high)[...,None]*np.array(tint,np.float32)*k).clip(0,255).astype(np.uint8))
    if kind=="directional":
        return cv.blur(im,(2*round(w*.033*k)+1,1))
    if kind=="sharpen":
        return cv.addWeighted(im,1+k,cv.GaussianBlur(im,(0,0),1),-k,0)
    if kind=="zoom_blur":
        out=im
        for j in range(1,7):
            out=mix(out,warp(im,1+j*k*.02),1/(j+1))
        return out
    if kind=="mirror":
        return mix(im,cv.flip(im,1),k)
    if kind=="particles":
        out=im.copy()
        for x,y,s in np.random.default_rng(seed).random((70,3)):
            center=(int(w*((x+i*s*.03/fps)%1)),int(h*((y-i*s*.08/fps)%1)))
            cv.circle(out,center,max(1,round(s*w/350)),(180,225,255),-1,cv.LINE_AA)
        return mix(im,out,k)
    x,y=grid(h,w)
    if kind=="wave":
        return cv.remap(im,x+k*.025*w*np.sin(y*18/h+i*7/fps),y,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
    radius=1-k*.45*((x/w-.5)**2+(y/h-.5)**2)
    return cv.remap(im,(x-w/2)*radius+w/2,(y-h/2)*radius+h/2,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)


def overlay(image, plan, i, fps):
    """Apply the plan's overlay stack to one global frame."""
    fx = plan.get("fx") or {}
    specs = fx.get("overlays") or []
    if not specs:
        return image
    out = image
    for spec in specs:
        start,end=spec.get("start",0),spec.get("end",plan.get("frames",i+1))
        if not start<=i<end:
            continue
        kind = spec.get("kind")
        if kind not in OVERLAY_KINDS:
            raise ValueError(f"Unknown overlay kind: {kind}")
        amount = float(spec.get("amount", 0.5))
        if spec.get("keys"):
            amount*=_keys((i-start)/max(1,end-start-1),spec["keys"])
        if not amount: continue
        if not 0 <= amount <= 1:
            raise ValueError("overlay amount must stay in 0..1")
        seed = int(spec.get("seed", 0)) + i * 7919
        if kind=="refraction":
            import lens
            out=lens.apply(out,p=(i-start)/max(1,end-start-1),amount=amount,
                           clock=i/fps,direction=spec.get("direction",1),alpha=spec.get("alpha",1))
        elif kind == "film_grain":
            out = _grain(out, amount, seed)
        elif kind == "dust":
            out = _dust(out, amount, seed)
        elif kind == "halftone":
            out = _halftone(out, amount, seed, int(spec.get("cell", 7)))
        elif kind == "light_leak":
            out = _light_leak_overlay(out, amount, seed, i, fps)
        elif kind == "vignette":
            out = np.clip(out.astype(np.float32) * (1 - _vignette(*out.shape[:2]) * amount),
                          0, 255).astype(np.uint8)
        elif kind == "letterbox":
            out = _letterbox(out, spec.get("ratio", 2.39), amount)
        elif kind == "scanlines":
            out = _scanlines(out, amount, seed)
        elif kind == "vhs":
            out = _vhs(out, amount, seed, i)
        elif kind == "chromatic":
            out = _chromatic(out, amount, seed)
        elif kind == "bloom":
            out = _bloom(out, amount, seed)
        elif kind == "glitch_lines":
            out = _glitch_lines(out, amount, seed, i)
        elif kind == "safe_area":
            out = _safe_area(out, amount)
        else:
            out=process(out,kind,amount,i,fps,spec.get("seed",0))
    return out


# --------------------------------------------------------------------------
# validation
# --------------------------------------------------------------------------
def check_keys(keys,lo,hi):
    if not isinstance(keys,list) or not 2<=len(keys)<=512 or keys[0][0]!=0 or keys[-1][0]!=1:
        raise ValueError("Curve must cover 0..1")
    prev=-1
    for t,v in keys:
        if not prev<t<=1 or not lo<=v<=hi:
            raise ValueError("Invalid curve")
        prev=t


def validate_fx(plan):
    """Refuse specs that would render an unusable or unsafe result."""
    fx = plan.get("fx") or {}
    if not isinstance(fx, dict):
        raise ValueError("fx must be an object")
    fps = plan["fps"]
    for spec in fx.get("overlays") or []:
        if not 0<=spec.get("alpha",1)<=1 or spec.get("direction",1) not in (-1,1):
            raise ValueError("Invalid shader controls")
        a,b=spec.get("start",0),spec.get("end",plan["frames"])
        if type(a)!=int or type(b)!=int or not 0<=a<b<=plan["frames"] or not 1<=spec.get("cell",7)<=128:
            raise ValueError("Invalid overlay interval or cell")
        if "keys" in spec: check_keys(spec["keys"],0,1)
        if spec.get("kind") not in OVERLAY_KINDS:
            raise ValueError(f"Unknown overlay kind: {spec.get('kind')}")
        amount = spec.get("amount", 0.5)
        if not isinstance(amount, (int, float)) or not 0 <= float(amount) <= 1:
            raise ValueError("overlay amount must stay in 0..1")
        if spec.get("kind") == "safe_area" and amount:
            raise ValueError("safe_area guides are review-only and cannot be rendered")
        if spec.get("kind") == "letterbox":
            ratio = spec.get("ratio", 2.39)
            if not isinstance(ratio, (int, float)) or not 1.0 <= float(ratio) <= 4.0:
                raise ValueError("letterbox ratio must stay in 1.0..4.0")
    for spec in fx.get("impacts") or []:
        if spec.get("kind") not in IMPACT_KINDS:
            raise ValueError(f"Unknown impact kind: {spec.get('kind')}")
        frame = spec.get("frame")
        if type(frame) is not int or not 0 <= frame < plan["frames"]:
            raise ValueError("impact frame outside the timeline")
        duration=spec.get("duration",max(1,round(.25*fps)))
        limit={"shake":.04,"flash":.32}.get(spec["kind"],.6)
        if (type(duration)!=int or duration<1 or not 0<=spec.get("amount",.05)<=limit
                or not .5<=spec.get("decay",2)<=8):
            raise ValueError("Impact duration, intensity or decay out of bounds")
    # Photosensitivity: a bright flash must not repeat faster than 3 per second.
    flashes = [s["frame"] for s in fx.get("impacts") or [] if s.get("kind") == "flash"]
    frame=0
    for clip in plan.get("clips") or []:
        if clip.get("direction",1) not in (-1,1): raise ValueError("Direction must be -1 or 1")
        if clip.get("transition") in ("flash","light_leak","film_burn"):
            flashes.append(frame)
        frame+=clip.get("frames",0)
        cam = clip.get("camera") or {}
        if cam:
            if ("duration" in cam and (type(cam["duration"])!=int or cam["duration"]<2)
                    or type(cam.get("motion_samples",1))!=int or not 1<=cam.get("motion_samples",1)<=7
                    or not 0<=cam.get("shutter",.5)<=1):
                raise ValueError("Invalid camera sampling")
            if "rotation" in cam: check_keys(cam["rotation"],-12,12)
            if "zoom" in cam: check_keys(cam["zoom"]["keys"],1,2.5)
            for axis in ("pan_x","pan_y"):
                if axis in cam: check_keys(cam[axis],-.25,.25)
            sh=cam.get("shake",{})
            if not (0<=sh.get("frequency",10)<=30 and 0<=sh.get("damping",0)<=15
                    and abs(sh.get("rotation",2))<=40 and all(abs(sh.get(a,1))<=1 for a in ("x","y"))):
                raise ValueError("Unsafe camera motion")
            camera(np.zeros((16, 16, 3), np.uint8), cam, 0, 2, fps)
    if any(gap<fps/2 for gap in np.diff(sorted(flashes))):
        raise ValueError("Space flashes and bright transitions by half a second")
    return True
