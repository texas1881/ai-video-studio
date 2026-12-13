"""Colour management: LUT import, reference-grade correction and skin protection.

What is supported, stated exactly so nothing here is mistaken for more:
   - .cube  : normalized 3D LUT (TITLE, DOMAIN_MIN/MAX, LUT_3D_SIZE)
  - .3dl   : Lustre/Resolve mesh LUT (``LUT_3D_SIZE`` header or a bare size line,
             integer 0..1023 or float 0..1 meshes)
  - .look  : ASC CDL text/XML carrying Slope, Offset, Power and Saturation only

Arbitrary After Effects .look binaries, .cUBE-packed presets and vendor plugin
state are NOT parsed and are refused rather than guessed at.

Security rules for every import: the path must resolve inside assets/, the file
is size- and line-capped, all numbers must be finite, .look documents must not
carry a DOCTYPE or ENTITY declaration, and nothing is ever fetched over a network.
"""
import math
import re
from functools import lru_cache
from pathlib import Path

import cv2 as cv
import numpy as np

from common import asset, digest

MAX_LUT_BYTES = 64 * 1024 * 1024
MAX_LUT_LINES = 4_000_000
MAX_LUT_SIZE = 65
MIN_LUT_SIZE = 2


# --------------------------------------------------------------------------
# import
# --------------------------------------------------------------------------
def resolve_asset(relative):
    """Resolve a plan-supplied asset path and refuse anything outside assets/."""
    if not isinstance(relative, str) or not relative:
        raise ValueError("Expected a relative asset path")
    path = asset(relative)
    if path.stat().st_size > MAX_LUT_BYTES:
        raise ValueError("LUT file exceeds the 64 MB import cap")
    return path


def _read_lines(path):
    text = path.read_text("utf-8-sig", errors="replace")
    if len(text) > MAX_LUT_BYTES:
        raise ValueError("LUT file exceeds the 64 MB import cap")
    lines = [ln.strip() for ln in text.splitlines()]
    if len(lines) > MAX_LUT_LINES:
        raise ValueError("LUT exceeds the line cap")
    return lines


def _numbers(tokens, expected, where):
    if len(tokens) != expected:
        raise ValueError(f"{where}: expected {expected} numbers")
    try:
        values = [float(t) for t in tokens]
    except ValueError:
        raise ValueError(f"{where}: non-numeric value")
    if not all(math.isfinite(v) for v in values):
        raise ValueError(f"{where}: non-finite value")
    return values


def _cube(path):
    """Parse a .cube file into (size, table[N,N,N,3]) with R varying fastest."""
    lines = _read_lines(path)
    size = None
    domain_min = [0.0, 0.0, 0.0]
    domain_max = [1.0, 1.0, 1.0]
    data = []
    one_d = None
    for raw in lines:
        if not raw or raw.startswith("#"):
            continue
        upper = raw.upper()
        if upper.startswith("TITLE"):
            continue
        if upper.startswith("DOMAIN_MIN"):
            domain_min = _numbers(raw.split()[1:], 3, "DOMAIN_MIN")
            continue
        if upper.startswith("DOMAIN_MAX"):
            domain_max = _numbers(raw.split()[1:], 3, "DOMAIN_MAX")
            continue
        if upper.startswith("LUT_1D_SIZE"):
            one_d = int(raw.split()[1])
            continue
        if upper.startswith("LUT_3D_SIZE"):
            size = int(raw.split()[1])
            continue
        if upper.startswith("LUT_3D_INPUT_RANGE"):
            low, high = _numbers(raw.split()[1:], 2, "LUT_3D_INPUT_RANGE")
            domain_min, domain_max = [low]*3, [high]*3
            continue
        if len(data)>=MAX_LUT_SIZE**3:
            raise ValueError("Oversized cube")
        data.append(_numbers(raw.split(), 3, "cube row"))
    if one_d is not None:
        raise ValueError("1D .cube LUTs are not supported; use a 3D LUT")
    if size is None:
        raise ValueError(".cube is missing LUT_3D_SIZE")
    if not MIN_LUT_SIZE <= size <= MAX_LUT_SIZE:
        raise ValueError(f"LUT_3D_SIZE must stay in {MIN_LUT_SIZE}..{MAX_LUT_SIZE}")
    if len(data) != size ** 3:
        raise ValueError(f".cube declares {size}^3 but carries {len(data)} rows")
    table = np.asarray(data, np.float32).reshape(size, size, size, 3)
    span = [hi - lo for lo, hi in zip(domain_min, domain_max)]
    if any(s <= 0 for s in span):
        raise ValueError("Invalid .cube domain")
    if domain_min != [0]*3 or domain_max != [1]*3:
        raise ValueError("Only normalized input domains supported")
    if not np.isfinite(table).all():
        raise ValueError("Invalid cube values")
    return size, table


def _3dl(path):
    """Parse a .3dl mesh LUT. Accepts a header line or a bare integer size."""
    lines = [ln for ln in _read_lines(path) if ln and not ln.startswith("#")]
    size = None
    body = []
    for raw in lines:
        upper = raw.upper()
        if upper.startswith("LUT_3D_SIZE"):
            size = int(raw.split()[1])
            continue
        if upper.startswith("LUT_3D_INPUT_RANGE"):
            if _numbers(raw.split()[1:],2,"3dl domain")!=[0,1]:
                raise ValueError("Unnormalized .3dl domain")
            continue
        if upper.startswith(("3D", "MESH", "LUT")) and len(raw.split()) <= 3:
            head = raw.split()
            if len(head) == 1 and head[0].isdigit():
                size = int(head[0])
            elif len(head) == 2 and head[1].isdigit():
                size = int(head[1])
            continue
        if size is None and len(raw.split()) == 1 and raw.split()[0].isdigit():
            size = int(raw.split()[0])
            continue
        if len(body)>=MAX_LUT_SIZE**3: raise ValueError("Oversized .3dl")
        body.append(_numbers(raw.split(), 3, "3dl row"))
    if size is None:
        raise ValueError(".3dl is missing a LUT size")
    if not MIN_LUT_SIZE <= size <= MAX_LUT_SIZE:
        raise ValueError(f".3dl size must stay in {MIN_LUT_SIZE}..{MAX_LUT_SIZE}")
    if len(body) != size ** 3:
        raise ValueError(f".3dl declares {size}^3 but carries {len(body)} rows")
    table = np.asarray(body, np.float32).reshape(size, size, size, 3)
    # The supported mesh lists blue fastest, unlike .cube.
    table=table.transpose(2,1,0,3).copy()
    peak = float(table.max())
    if table.min()<0: raise ValueError("Negative .3dl value")
    if peak > 1:
        if peak > 1023 or np.any(table!=np.floor(table)):
            raise ValueError(".3dl values outside the 0..1023 integer range")
        table = table / 1023.0
    return size, np.clip(table, 0.0, 1.0)


def _look(path):
    """Parse an ASC CDL .look. Only Slope / Offset / Power / Saturation are read."""
    raw = path.read_text("utf-8-sig", errors="replace")
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError(".look file exceeds the 4 MB cap")
    if "\0" in raw or re.search(r"<!DOCTYPE|<!ENTITY", raw, re.IGNORECASE):
        raise ValueError(".look carries a DTD/ENTITY declaration and was refused")
    import xml.etree.ElementTree as ET
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return _look_cdl_text(raw)
    found = {}
    for node in root.iter():
        tag = node.tag.split("}")[-1].lower()
        if tag in ("slope", "offset", "power", "saturation") and node.text:
            if tag in found: raise ValueError("Multiple corrections require an explicit selection")
            found[tag] = node.text.split()
    if not found:
        raise ValueError(".look carries no ASC CDL fields")
    return _cdl_from(found)


def _look_cdl_text(raw):
    found = {}
    for tag in ("slope", "offset", "power", "saturation"):
        m = re.search(rf"<{tag}>\s*([^<]+)\s*</{tag}>", raw, re.IGNORECASE)
        if m:
            found[tag] = m.group(1).split()
    if not found:
        raise ValueError(".look carries no ASC CDL fields")
    return _cdl_from(found)


def _cdl_from(found):
    def triple(name, default):
        if name not in found:
            return np.asarray(default, np.float32)
        values = _numbers(found[name], 3, name)
        return np.asarray(values, np.float32)
    slope = triple("slope", [1, 1, 1])
    offset = triple("offset", [0, 0, 0])
    power = triple("power", [1, 1, 1])
    if np.any(power <= 0):
        raise ValueError(".look power must stay positive")
    if "saturation" in found:
        sat = _numbers(found["saturation"], 1, "saturation")[0]
    else:
        sat = 1.0
    if not 0 <= sat <= 4:
        raise ValueError(".look saturation must stay in 0..4")
    return {"kind": "cdl", "slope": slope, "offset": offset, "power": power, "saturation": sat}


def load(relative):
    path = resolve_asset(relative)
    return _load(relative,digest(path))


@lru_cache(maxsize=8)
def _load(relative, fingerprint):
    path = resolve_asset(relative)
    if digest(path)!=fingerprint:
        raise ValueError("Changed LUT")
    suffix = path.suffix.lower()
    if suffix == ".cube":
        size, table = _cube(path)
        return {"kind": "lut3d", "size": size, "table": table, "path": relative}
    if suffix == ".3dl":
        size, table = _3dl(path)
        return {"kind": "lut3d", "size": size, "table": table, "path": relative}
    if suffix in (".look", ".cdl", ".xml"):
        doc = _look(path)
        doc["path"] = relative
        return doc
    raise ValueError(f"Unsupported LUT format: {suffix}")


# --------------------------------------------------------------------------
# sampling
# --------------------------------------------------------------------------
def sample_lut(image, table, size):
    """Trilinear sample of a [N,N,N,3] table over a float BGR image in 0..1.

    The table axis order follows .cube convention: index 0 is blue, index 2 is
    red (red varies fastest). Table entries are RGB; output is BGR.
    """
    n = size - 1
    b = np.clip(image[..., 0], 0, 1) * n
    g = np.clip(image[..., 1], 0, 1) * n
    r = np.clip(image[..., 2], 0, 1) * n
    b0 = np.floor(b).astype(np.int32)
    g0 = np.floor(g).astype(np.int32)
    r0 = np.floor(r).astype(np.int32)
    b1 = np.minimum(b0 + 1, n)
    g1 = np.minimum(g0 + 1, n)
    r1 = np.minimum(r0 + 1, n)
    fb = (b - b0).astype(np.float32)
    fg = (g - g0).astype(np.float32)
    fr = (r - r0).astype(np.float32)

    def at(ri, gi, bi):
        return table[bi, gi, ri, ::-1]

    c000, c001 = at(r0, g0, b0), at(r0, g0, b1)
    c010, c011 = at(r0, g1, b0), at(r0, g1, b1)
    c100, c101 = at(r1, g0, b0), at(r1, g0, b1)
    c110, c111 = at(r1, g1, b0), at(r1, g1, b1)

    fb = fb[:, :, None]
    fg = fg[:, :, None]
    fr = fr[:, :, None]
    c00 = c000 * (1 - fb) + c001 * fb
    c01 = c010 * (1 - fb) + c011 * fb
    c10 = c100 * (1 - fb) + c101 * fb
    c11 = c110 * (1 - fb) + c111 * fb
    c0 = c00 * (1 - fg) + c01 * fg
    c1 = c10 * (1 - fg) + c11 * fg
    return c0 * (1 - fr) + c1 * fr


def apply_cdl(image, doc):
    out = np.clip(image, 0.0, 1.0)
    out = np.power(np.clip(out * doc["slope"][::-1] + doc["offset"][::-1], 0.0, 1.0), doc["power"][::-1])
    if abs(doc["saturation"] - 1.0) > 1e-4:
        luma = _luma(out)
        out = luma + (out - luma) * doc["saturation"]
    return np.clip(out, 0.0, 1.0)


# --------------------------------------------------------------------------
# correction
# --------------------------------------------------------------------------
def _luma(image):
    return (image * np.array([0.0722, 0.7152, 0.2126], np.float32)).sum(axis=2, keepdims=True)


def skin_mask(image):
    """Normalized skin-tone mask from YCrCb ranges plus a luma floor.

    This is a colour-space heuristic, not a face detector. It exists to keep the
    correction from pushing skin off its natural hue, and it is smoothed so the
    protection does not produce patchy edges.
    """
    ycrcb = cv.cvtColor(np.clip(image * 255, 0, 255).astype(np.uint8), cv.COLOR_BGR2YCrCb)
    y, cr, cb = cv.split(ycrcb.astype(np.float32))
    cr_ok = np.clip((cr - 133.0) / 8.0, 0, 1) * np.clip((173.0 - cr) / 8.0, 0, 1)
    cb_ok = np.clip((cb - 77.0) / 8.0, 0, 1) * np.clip((127.0 - cb) / 8.0, 0, 1)
    y_ok = np.clip((y - 40.0) / 30.0, 0, 1)
    mask = (cr_ok * cb_ok * y_ok).astype(np.float32)
    return cv.GaussianBlur(mask, (0, 0), max(1.0, min(image.shape[:2]) * 0.01))


def neutral_ops(image, spec):
    """Exposure, contrast and highlight recovery - operations that carry no hue."""
    out = image.astype(np.float32)
    ev = float(spec.get("exposure", 0.0))
    if not -3.0 <= ev <= 3.0:
        raise ValueError("exposure must stay in -3..+3 EV")
    if ev:
        out *= 2.0 ** ev
    contrast = float(spec.get("contrast", 1.0))
    if not 0.0 <= contrast <= 3.0:
        raise ValueError("contrast must stay in 0..3")
    if contrast != 1.0:
        out = (out - 0.5) * contrast + 0.5
    knee = float(spec.get("highlight_recovery", 0.0))
    if not 0.0 <= knee <= 1.0:
        raise ValueError("highlight_recovery must stay in 0..1")
    if knee:
        # Soft shoulder above 0.72: highlights roll off instead of clipping.
        over = np.clip(out - 0.72, 0.0, None)
        out = np.minimum(out, 0.72) + over / (1.0 + knee * 3.0 * over)
    return out


def chroma_ops(image, spec):
    """White balance, tint, lift/gamma/gain and saturation - operations that
    move colour and therefore need skin protection afterwards."""
    out = np.clip(image, 0.0, 1.0).copy()
    temp = float(spec.get("temperature", 0.0))
    tint = float(spec.get("tint", 0.0))
    if not -1.0 <= temp <= 1.0 or not -1.0 <= tint <= 1.0:
        raise ValueError("temperature/tint must stay in -1..1")
    if temp or tint:
        out[..., 2] += temp * 0.12
        out[..., 0] -= temp * 0.12
        out[..., 1] += tint * 0.10
        out[..., 0] -= tint * 0.04
    lift = np.asarray(spec.get("shadow_tint", [0.0, 0.0, 0.0]), np.float32)
    if lift.shape != (3,) or not np.all(np.abs(lift) <= 0.25):
        raise ValueError("shadow_tint must be three values in -0.25..0.25 (BGR)")
    gain = np.asarray(spec.get("highlight_tint", [0.0, 0.0, 0.0]), np.float32)
    if gain.shape != (3,) or not np.all(np.abs(gain) <= 0.25):
        raise ValueError("highlight_tint must be three values in -0.25..0.25 (BGR)")
    if np.any(lift) or np.any(gain):
        luma = _luma(out)
        shadow = np.clip(1.0 - luma * 2.2, 0.0, 1.0)
        high = np.clip((luma - 0.55) * 2.2, 0.0, 1.0)
        out += lift * shadow + gain * high
    gamma = float(spec.get("gamma", 1.0))
    if not 0.2 <= gamma <= 5.0:
        raise ValueError("gamma must stay in 0.2..5")
    if gamma != 1.0:
        out = np.power(np.clip(out, 0.0, 1.0), 1.0 / gamma)
    sat = float(spec.get("saturation", 1.0))
    if not 0.0 <= sat <= 3.0:
        raise ValueError("saturation must stay in 0..3")
    if sat != 1.0:
        luma = _luma(out)
        out = luma + (out - luma) * sat
    if "rgb" in spec:
        for j,keys in enumerate(spec["rgb"][::-1]):
            x,y=zip(*keys)
            if x[0]!=0 or x[-1]!=1 or min(np.diff(x))<=0 or not np.isfinite(keys).all() or min(y)<0 or max(y)>1:
                raise ValueError("Expected normalized RGB curves")
            out[...,j]=np.interp(out[...,j],x,y)
    if "vibrance" in spec or "select" in spec:
        h,l,s=cv.split(cv.cvtColor(np.clip(out,0,1),cv.COLOR_BGR2HLS))
        s*=1+spec.get("vibrance",0)*(1-s)
        for hue,width,shift,saturation,lightness in spec.get("select",[]):
            if not (0<width<=180 and abs(shift)<=180 and 0<=saturation<=3 and abs(lightness)<=1):
                raise ValueError("HSL selection out of bounds")
            weight=np.maximum(0,1-np.abs((h-hue+180)%360-180)/width)
            h=(h+weight*shift)%360
            s*=1+weight*(saturation-1)
            l+=weight*lightness
        out=cv.cvtColor(cv.merge((h,l.clip(0,1),s.clip(0,1))),cv.COLOR_HLS2BGR)
    if "gradient" in spec:
        a,b,strength=spec["gradient"]
        if not 0<=strength<=1:
            raise ValueError("Gradient mix")
        a,b=[np.array(list(bytes.fromhex(c.removeprefix("#")))[::-1],np.float32).reshape(3)/255 for c in (a,b)]
        out=out*(1-strength)+(a+(b-a)*_luma(out))*strength
    return np.clip(out, 0.0, 1.0)


def protect_skin(original, corrected, amount):
    """Pull skin pixels' hue and saturation back toward the original capture.

    Hue is blended circularly so a wrap across 0/180 degrees cannot flip a face
    to the complementary colour.
    """
    if not 0.0 <= amount <= 1.0:
        raise ValueError("skin_protection must stay in 0..1")
    if amount == 0:
        return corrected
    mask = skin_mask(original) * amount
    o = cv.cvtColor(np.clip(original * 255, 0, 255).astype(np.uint8), cv.COLOR_BGR2HSV)
    c = cv.cvtColor(np.clip(corrected * 255, 0, 255).astype(np.uint8), cv.COLOR_BGR2HSV)
    oh, os_, ov = cv.split(o.astype(np.float32))
    ch, cs, cvv = cv.split(c.astype(np.float32))
    dh = (ch - oh + 90.0) % 180.0 - 90.0
    hue = (oh + dh * (1.0 - mask)) % 180.0
    sat = cs * (1.0 - mask) + os_ * mask
    merged = cv.merge((hue, sat, cvv))
    out = cv.cvtColor(np.clip(merged, 0, 255).astype(np.uint8), cv.COLOR_HSV2BGR)
    return np.where(mask[...,None]>0,out.astype(np.float32)/255,corrected)


def correct(image, spec):
    """Full correction chain for one BGR uint8 frame. Returns float 0..1."""
    if not spec:
        return image.astype(np.float32) / 255.0
    original = image.astype(np.float32) / 255.0
    out = neutral_ops(original, spec)
    doc = spec.get("lut")
    if doc:
        lut = _load(doc,spec["lut_sha256"]) if "lut_sha256" in spec else load(doc)
        before=out
        if lut["kind"] == "lut3d":
            out = np.empty_like(before)
            for y in range(0,len(out),96):
                out[y:y+96] = sample_lut(before[y:y+96],lut["table"],lut["size"])
        else:
            out = apply_cdl(out, lut)
        out=cv.addWeighted(before,1-spec.get("mix",1),out,spec.get("mix",1),0)
    out = chroma_ops(out, spec)
    out = protect_skin(original, out, float(spec.get("skin_protection", 0.0)))
    return np.clip(out, 0.0, 1.0)


def apply_uint8(image, spec):
    if not spec:
        return image
    if spec.keys() <= {"gamma","contrast","exposure","highlight_recovery","saturation"}:
        table=tonal_curve(tuple(sorted(spec.items())))
        out=cv.LUT(image,table)
        sat=spec.get("saturation",1)
        if sat!=1:
            matrix=np.eye(3,dtype=np.float32)*sat+np.array([.0722,.7152,.2126],np.float32)*(1-sat)
            out=cv.transform(out,matrix)
        return out
    return np.clip(correct(image, spec) * 255.0 + 0.5, 0, 255).astype(np.uint8)


@lru_cache(maxsize=64)
def tonal_curve(config):
    spec=dict(config)
    levels=neutral_ops(np.arange(256,dtype=np.float32)/255,spec)
    return np.rint(np.clip(levels,0,1)**(1/spec.get("gamma",1))*255).astype(np.uint8)


def validate_color(plan):
    """Refuse colour specs that cannot be honoured before a single frame renders."""
    for spec in [plan.get("color")] + [c.get("color") for c in plan.get("clips") or []]:
        if not spec:
            continue
        if not isinstance(spec, dict):
            raise ValueError("color must be an object")
        lut = spec.get("lut")
        if lut:
            if not isinstance(lut, str):
                raise ValueError("color.lut must be an assets/-relative path")
            fingerprint=digest(resolve_asset(lut))
            if spec.setdefault("lut_sha256",fingerprint)!=fingerprint:
                raise ValueError("Changed LUT")
            _load(lut,fingerprint)
        if not 0<=spec.get("mix",1)<=1 or abs(spec.get("vibrance",0))>1 or len(spec.get("rgb",[0]*3))!=3:
            raise ValueError("Invalid colour parameters")
        neutral_ops(np.zeros((4, 4, 3), np.float32), spec)
        chroma_ops(np.full((4, 4, 3), 0.5, np.float32), spec)
        amount = float(spec.get("skin_protection", 0.0))
        if not 0.0 <= amount <= 1.0:
            raise ValueError("skin_protection must stay in 0..1")
    return True
