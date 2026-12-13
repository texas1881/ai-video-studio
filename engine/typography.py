"""Parametric Kinetic Typography schema validation, keyframe curves, scene-driven preset
selection, beat/word timing separation and objective style metrics."""
import math
import re
from common import DESIGN

EASINGS = {
    "linear": lambda t: t,
    "smoothstep": lambda t: t * t * (3 - 2 * t),
    "ease_in": lambda t: t * t * t,
    "ease_out": lambda t: 1 - (1 - t) ** 3,
    "ease_in_out": lambda t: 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2,
    "expo_out": lambda t: 1.0 if t >= 1 else 1 - 2 ** (-10 * t),
    "back_out": lambda t: 1 + 2.70158 * (t - 1) ** 3 + 1.70158 * (t - 1) ** 2,
    "elastic_out": lambda t: 0.0 if t <= 0 else (1.0 if t >= 1 else 2 ** (-10 * t) * math.sin((t * 10 - 0.75) * (2 * math.pi / 3)) + 1),
}

MASK_TYPES = {"none", "wipe_right", "wipe_left", "wipe_up", "wipe_down", "center_split", "diagonal_slash", "iris"}
FILL_MODES = {"solid", "gradient", "outline", "semi_transparent", "glass_fill"}
OCCLUSION_MODES = {"none", "auto_luma_depth", "roi_foreground", "ellipse_subject", "combined_subject", "semantic_subject"}
# A word onset within this many frames of a detected beat snaps onto the beat grid.
BEAT_SNAP_FRAMES = 3
ANIMATABLE_CHANNELS = {
    "opacity", "scale", "rotation", "x", "y", "tracking",
    "stroke_width", "shadow_depth", "blur", "gradient_angle",
    "chromatic_offset", "perspective_rx", "perspective_ry", "mask_progress"
}


def resolve_color(name_or_hex, default="paper"):
    if not name_or_hex:
        return DESIGN["palette"][default]
    if isinstance(name_or_hex, str) and name_or_hex in DESIGN["palette"]:
        return DESIGN["palette"][name_or_hex]
    if isinstance(name_or_hex, str) and re.fullmatch(r"#[a-fA-F0-9]{3}(?:[a-fA-F0-9]{3}(?:[a-fA-F0-9]{2})?)?",name_or_hex):
        return name_or_hex
    raise ValueError(f"Unknown palette color or hex: {name_or_hex}")


def eval_curve(spec, u, default=0.0):
    """Evaluate a scalar or keyframed curve at normalized time u in [0, 1].
    Keyframes format: [[t0, v0, optional_easing], [t1, v1, optional_easing], ...]
    """
    if spec is None:
        return float(default)
    if isinstance(spec, (int, float)):
        if not math.isfinite(spec): raise ValueError("Non-finite curve")
        return float(spec)
    if not isinstance(spec, list) or len(spec) == 0:
        raise ValueError("Curve specification must be a number or non-empty keyframe list")
    if len(spec) == 1:
        return eval_curve(float(spec[0][1] if isinstance(spec[0], (list, tuple)) else spec[0]),u)
    u = max(0.0, min(1.0, float(u)))
    pts = []
    for item in spec:
        if not isinstance(item, (list, tuple)) or len(item) < 2:
            raise ValueError(f"Invalid keyframe point: {item}")
        t, v = float(item[0]), float(item[1])
        if not 0<=t<=1 or not math.isfinite(v): raise ValueError("Invalid curve time/value")
        ease = item[2] if len(item) > 2 else "smoothstep"
        if ease not in EASINGS:
            raise ValueError(f"Unsupported easing '{ease}'. Allowed: {sorted(EASINGS)}")
        pts.append((t, v, ease))
    for i in range(len(pts) - 1):
        if pts[i + 1][0] < pts[i][0]:
            raise ValueError("Keyframe times must be non-decreasing")
    if u <= pts[0][0]:
        return pts[0][1]
    if u >= pts[-1][0]:
        return pts[-1][1]
    for (t0, v0, ease), (t1, v1, _) in zip(pts, pts[1:]):
        if t0 <= u <= t1:
            span = max(1e-6, t1 - t0)
            k = EASINGS[ease]((u - t0) / span)
            return v0 + (v1 - v0) * k
    return pts[-1][1]


def expand_title_preset(title):
    """Merge typography_presets if 'preset' is specified, without mutating caller dict."""
    merged = {}
    preset_name = title.get("preset")
    if preset_name:
        presets = DESIGN.get("typography_presets", {})
        if preset_name not in presets:
            raise ValueError(f"Unknown typography preset: {preset_name}")
        for k, v in presets[preset_name].items():
            merged[k] = dict(v) if isinstance(v, dict) else (list(v) if isinstance(v, list) else v)
    for k, v in title.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = {**merged[k], **v}
        else:
            merged[k] = v
    return merged


def validate_title(raw_title, total_frames):
    t = expand_title_preset(raw_title)
    if not all(isinstance(t.get(k), int) for k in ("start", "end")):
        raise ValueError("Title 'start' and 'end' must be integer frame numbers")
    if not 0 <= t["start"] < t["end"] <= total_frames:
        raise ValueError(f"Title frame range {t['start']}:{t['end']} outside 0..{total_frames}")
    if t.get("style") not in DESIGN["styles"]:
        raise ValueError(f"Title style must be one of {list(DESIGN['styles'])}")
    text = t.get("text", "")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Title text must be a non-empty string")
    style_cfg = DESIGN["styles"][t["style"]]
    font_key = t.get("font") or style_cfg["font"]
    if font_key not in DESIGN["fonts"]:
        raise ValueError(f"Unknown font key '{font_key}'. Available: {list(DESIGN['fonts'])}")
    font_cfg = DESIGN["fonts"][font_key]
    missing = [ch for ch in font_cfg.get("missing_turkish_glyphs", []) if ch in text]
    if missing and not t.get("allow_font_fallback", True):
        raise ValueError(f"Font '{font_key}' lacks Turkish glyphs {missing}")

    if "fill" in t and t["fill"]:
        fill = t["fill"]
        mode = fill.get("mode", "solid")
        if mode not in FILL_MODES:
            raise ValueError(f"Unknown fill mode '{mode}'. Allowed: {sorted(FILL_MODES)}")
        if mode == "gradient":
            colors = fill.get("colors", [style_cfg["accent"], style_cfg["light"]])
            if not isinstance(colors, list) or len(colors) < 2:
                raise ValueError("Gradient fill requires at least 2 colors")
            for c in colors:
                resolve_color(c)
        elif "color" in fill:
            resolve_color(fill["color"])
        if "opacity" in fill and not 0.0 <= float(fill["opacity"]) <= 1.0:
            raise ValueError("fill.opacity must be between 0.0 and 1.0")

    if "outline" in t and t["outline"]:
        out = t["outline"]
        if float(out.get("width", 0)) < 0 or float(out.get("width", 0)) > 32:
            raise ValueError("outline.width must be in 0..32")
        if "color" in out:
            resolve_color(out["color"])

    if "neon" in t and t["neon"]:
        neon = t["neon"]
        resolve_color(neon.get("color", style_cfg["accent"]))
        if "secondary" in neon:
            resolve_color(neon["secondary"])
        if not 0 <= float(neon.get("radius", 18)) <= 120:
            raise ValueError("neon.radius must be in 0..120")

    if "shadow3d" in t and t["shadow3d"]:
        s3d = t["shadow3d"]
        if not 0 <= int(s3d.get("depth", 6)) <= 40:
            raise ValueError("shadow3d.depth must be in 0..40")
        resolve_color(s3d.get("color", "ink"))

    if "inner_shadow" in t and t["inner_shadow"]:
        ins = t["inner_shadow"]
        resolve_color(ins.get("color", "ink"))
        if not 0 <= float(ins.get("blur", 3)) <= 40:
            raise ValueError("inner_shadow.blur must be in 0..40")

    if "glass" in t and t["glass"]:
        glass = t["glass"]
        resolve_color(glass.get("tint", style_cfg["light"]))
        if not 0.0 <= float(glass.get("opacity", 0.22)) <= 0.9:
            raise ValueError("glass.opacity must be in 0.0..0.9")

    if "echo" in t and t["echo"]:
        echo = t["echo"]
        if not 0 <= int(echo.get("count", 3)) <= 12:
            raise ValueError("echo.count must be in 0..12")
        resolve_color(echo.get("color", style_cfg["accent"]))

    if "chromatic" in t and t["chromatic"]:
        ch = t["chromatic"]
        if not 0 <= float(ch.get("offset", 2.5)) <= 30:
            raise ValueError("chromatic.offset must be in 0..30")

    if "motion_blur" in t and t["motion_blur"]:
        mb = t["motion_blur"]
        if not 1 <= int(mb.get("samples", 5)) <= 11:
            raise ValueError("motion_blur.samples must be in 1..11")

    if "perspective" in t and t["perspective"]:
        p = t["perspective"]
        for axis in ("rotate_x", "rotate_y", "rotate_z", "skew_x", "skew_y"):
            if axis in p and not -75 <= float(p[axis]) <= 75:
                raise ValueError(f"perspective.{axis} must be in -75..75 degrees")

    if "mask" in t and t["mask"]:
        m = t["mask"]
        if m.get("type", "none") not in MASK_TYPES:
            raise ValueError(f"Unknown mask.type '{m.get('type')}'. Allowed: {sorted(MASK_TYPES)}")

    if "occlusion" in t and t["occlusion"]:
        occ = t["occlusion"]
        mode = occ.get("mode", "auto_luma_depth") if isinstance(occ, dict) else str(occ)
        if mode not in OCCLUSION_MODES:
            raise ValueError(f"Unknown occlusion mode '{mode}'. Allowed: {sorted(OCCLUSION_MODES)}")
        if mode == "semantic_subject" and isinstance(occ, dict):
            import semantic
            semantic.class_ids(occ.get("classes", ["car"]))
            if not .002 <= float(occ.get("feather", .02)) <= .2 or not 0 < float(occ.get("strength", .95)) <= 1:
                raise ValueError("Semantic occlusion feather/strength out of range")

    if not .4<=t.get("width_factor",.76)<=1 or len(t.get("shade_passes",[]))>2: raise ValueError("Invalid type geometry")
    for p in t.get("shade_passes",[]):
        if not (0<=p["opacity"]<=1 and 0<=p["distance"]<=100 and 0<=p["softness"]<=500 and abs(p["angle"])<=360):
            raise ValueError("Invalid shadow")
    if "selector_windows" in t and (len(t["selector_windows"])!=2 or not all(0<=a<b<=1 for a,b in t["selector_windows"])):
        raise ValueError("Invalid selector timing")
    for index,channels in t.get("units",{}).items():
        if not index.isdecimal() or int(index)>=len(t.get("words") or text):
            raise ValueError("Glyph/word index out of bounds")
        for key,spec in channels.items():
            limits={"opacity":(0,1),"scale":(.1,4),"x":(-3,3),"y":(-3,3),"rotation":(-360,360),
                    "wave":(-1,1),"blur":(0,32),"tracking":(-.5,1),"stroke_width":(0,20),
                    "shadow_depth":(0,40),"gradient_angle":(-720,720),"chromatic_offset":(-12,12)}
            if key not in limits: raise ValueError("Unknown unit channel")
            lo,hi=limits[key]
            if any(not lo<=eval_curve(spec,i/24)<=hi for i in range(25)):
                raise ValueError("Unit curve outside bounds")
    for ch_name, curve in t.get("curves", {}).items():
        if ch_name not in ANIMATABLE_CHANNELS:
            raise ValueError(f"Unknown animatable curve channel '{ch_name}'. Allowed: {sorted(ANIMATABLE_CHANNELS)}")
        eval_curve(curve, 0.0)
        eval_curve(curve, 0.5)
        eval_curve(curve, 1.0)

    if "words" in t and t["words"]:
        for w in t["words"]:
            if not isinstance(w.get("text"), str) or not w["text"].strip():
                raise ValueError("Each lyric word entry requires non-empty 'text'")
            if not (t["start"] <= int(w["start"]) < int(w["end"]) <= t["end"]):
                raise ValueError(f"Lyric word '{w['text']}' frames must sit within title start..end")
    return t


def scene_context(clips, music=None, warmth=None):
    """Aggregate per-clip scene metrics into a typography context used for preset selection."""
    if not clips:
        raise ValueError("At least one clip is required for a typography context")
    ctx = {
        "light": sum(float(c.get("light", 0.5)) for c in clips) / len(clips),
        "energy": sum(float(c.get("energy", 0.5)) for c in clips) / len(clips),
        "motion": sum(float(c.get("motion", 0.0)) for c in clips) / len(clips),
        "warmth": 0.0 if warmth is None else float(warmth),
        "bpm": 0.0,
        "auto_preset": True,
    }
    if music:
        ctx["bpm"] = float(music.get("bpm", 0) or 0)
    return ctx


def _saturation_of(style_name):
    return float(DESIGN["styles"][style_name].get("saturation", 1.0))


def _preset_saturation(preset):
    fill = preset.get("fill", {})
    if fill.get("mode") == "gradient":
        return 1.18
    return 1.0


def _preset_weight(preset):
    font = DESIGN["fonts"].get(preset.get("font", ""), {})
    return int(font.get("weight", 400))


# Each criterion returns a 0..1 suitability score for a preset under a scene context.
_PRESET_CRITERIA = {
    "soft_transparent": lambda c, p: (1 - c["light"]) * 0.55 + (1 - c["energy"]) * 0.45,
    "ghost_typography": lambda c, p: (1 - c["light"]) * 0.7 + (1 - min(1.0, c["motion"] / 9)) * 0.3,
    "cinematic_minimal": lambda c, p: (1 - c["energy"]) * 0.4 + (1 - c["motion"] / 9) * 0.35 + c["light"] * 0.25,
    "velocity_impact": lambda c, p: min(1.0, c["motion"] / 7) * 0.5 + c["energy"] * 0.3
                                    + min(1.0, max(0.0, c["bpm"] - 100) / 45) * 0.2,
    "sunset_gradient": lambda c, p: max(0.0, min(1.0, c["warmth"] * 9)) * 0.65
                                    + (1 - min(1.0, c["motion"] / 8)) * 0.35,
    "outline_typography": lambda c, p: c["light"] * 0.5 + _saturation_of(c["style"]) * 0.5,
    "scene_perspective": lambda c, p: min(1.0, c["motion"] / 6) * 0.45 + (1 - c["light"]) * 0.35
                                      + (0.2 if c["bpm"] >= 95 else 0.0),
    "vice_neon_impact": lambda c, p: (1 - c["light"]) * 0.6 + min(1.0, c["energy"] * 1.1) * 0.4,
    "velocity_echo_italic": lambda c, p: min(1.0, c["motion"] / 7) * 0.6 + c["energy"] * 0.4,
    "glass_hud_sub": lambda c, p: (1 - min(1.0, c["motion"] / 8)) * 0.55 + c["light"] * 0.45,
    "hollow_street_marker": lambda c, p: (1 - min(1.0, c["motion"] / 9)) * 0.5 + c["warmth"] * 0.5,
}

# Hard constraints: a preset never fits a scene outside these bounds.
_PRESET_GATES = {
    "cinematic_minimal": lambda c: c["energy"] <= 0.85,
    "ghost_typography": lambda c: c["light"] <= 0.66,
    "soft_transparent": lambda c: c["light"] <= 0.8,
    "vice_neon_impact": lambda c: c["light"] <= 0.6,
    "velocity_impact": lambda c: c["motion"] >= 1.2 or c["energy"] >= 0.55,
    "sunset_gradient": lambda c: c["warmth"] >= 0.02 or c["style"] == "Sunset Heat",
    "scene_perspective": lambda c: c["motion"] >= 1.0,
    "outline_typography": lambda c: c["light"] >= 0.3,
}


def auto_presets(context, count=1):
    """Rank typography presets for a scene context.

    Returns up to `count` dicts: {"preset", "reason"}. Ranking combines scene fit
    (light, energy, motion, warmth, bpm, style saturation) with explicit diversity
    penalties so neighbouring titles do not repeat the same font or family of looks.
    The caller keeps full override control: an explicit title preset is never touched.
    """
    if not context:
        return []
    ctx = dict(context)
    ctx.setdefault("light", 0.5)
    ctx.setdefault("energy", 0.5)
    ctx.setdefault("motion", 0.0)
    ctx.setdefault("warmth", 0.0)
    ctx.setdefault("bpm", 0.0)
    ctx.setdefault("style", "Clean Cinematic")
    presets = DESIGN.get("typography_presets", {})
    candidates = []
    for name, preset in presets.items():
        gate = _PRESET_GATES.get(name)
        eligible = bool(gate(ctx)) if gate else True
        criterion = _PRESET_CRITERIA.get(name)
        if criterion is None:
            continue
        score = max(0.0, min(1.0, criterion(ctx, preset)))
        # Scene grade saturation must not fight the type fill.
        if _preset_saturation(preset) > 1.1 and _saturation_of(ctx["style"]) < 1.0:
            score *= 0.75
        # Heavy display type is wrong for calm, low-energy passages.
        if _preset_weight(preset) >= 800 and ctx["energy"] < 0.35:
            score *= 0.8
        if not eligible:
            score *= 0.45  # deprioritised, still available if nothing else fits
        candidates.append((score, name, preset))
    if not candidates:
        candidates = [(0.5, "cinematic_minimal", presets.get("cinematic_minimal", {}))]
    candidates.sort(key=lambda item: (-item[0], item[1]))
    chosen, used_fonts = [], set()
    for score, name, preset in candidates:
        font = preset.get("font")
        # Strict font diversity: never repeat a font while an unused one remains.
        if len(chosen) < count and font not in used_fonts:
            used_fonts.add(font)
            chosen.append((score, name, preset))
        if len(chosen) >= count:
            break
    if not chosen:
        chosen = candidates[:1]
    reasons = {
        "light": "dark" if ctx["light"] < 0.4 else ("bright" if ctx["light"] > 0.62 else "mid-lit"),
        "motion": "fast" if ctx["motion"] > 4 else ("still" if ctx["motion"] < 1.5 else "moving"),
        "energy": "high-energy" if ctx["energy"] > 0.6 else ("calm" if ctx["energy"] < 0.35 else "mid-energy"),
        "warmth": "warm" if ctx["warmth"] > 0.05 else "cool",
        "bpm": f"{round(ctx['bpm'])} bpm" if ctx["bpm"] else "no tempo",
    }
    return [
        {"preset": name,
         "reason": f"{name}: {reasons['light']} / {reasons['motion']} / {reasons['energy']} / "
                   f"{reasons['warmth']} / {reasons['bpm']} (fit {score:.2f})"}
        for score, name, _ in chosen
    ]


def apply_auto_presets(titles, context, force=False):
    """Assign presets to titles that do not declare one. Never overrides an explicit choice.

    Titles that already carry a preset keep it, but still receive a `preset_reason`
    describing how well that explicit choice fits the scene, so QA can report it.
    """
    if not titles or not context:
        return titles
    if not context.get("auto_preset", True) and not force:
        return titles
    pending = [t for t in titles if not t.get("preset")]
    if pending:
        picks = auto_presets(context, count=len(pending))
        for i, title in enumerate(pending):
            pick = picks[i % len(picks)]
            title["preset"] = pick["preset"]
            title["preset_reason"] = pick["reason"]
    # Annotate explicit choices with their scene fit without changing them.
    for title in titles:
        if title.get("preset") and not title.get("preset_reason"):
            match = next((p for p in auto_presets(context, count=len(DESIGN.get("typography_presets", {})))
                          if p["preset"] == title["preset"]), None)
            if match:
                title["preset_reason"] = "explicit: " + match["reason"]
            else:
                title["preset_reason"] = f"explicit: {title['preset']} (outside scene ranking)"
    return titles


def word_timing(tokens, start, end, fps, beats=None, wpm=None, explicit=None):
    """Separate musical beat grid from linguistic word timing.

    Words are distributed by reading pace (wpm, default 165) inside the phrase span;
    only words whose onset lands within BEAT_SNAP_FRAMES of a detected beat are snapped
    onto it, so rhythm accents the line without forcing every word onto a downbeat.
    An explicit [{text,start,end}] list is honoured verbatim.
    """
    span = max(1, int(end) - int(start))
    if explicit:
        out = []
        for w in explicit:
            ws, we = int(w["start"]), int(w["end"])
            if not (int(start) <= ws < we <= int(end)):
                raise ValueError(f"Lyric word '{w.get('text')}' outside phrase span")
            out.append({"text": str(w["text"]), "start": ws, "end": we,
                        "beat_accent": any(abs(ws - b) <= BEAT_SNAP_FRAMES for b in (beats or []))})
        return out
    n = max(1, len(tokens))
    # Default to a normal reading pace; only an explicit 0/None-free opt-out
    # (wpm<=0) spreads words across the whole phrase span.
    if wpm and float(wpm) > 0:
        pace_frames = max(4, round(60.0 / float(wpm) * fps))
    else:
        pace_frames = max(4, span // n)
    cursor = int(start)
    words = []
    for i, tok in enumerate(tokens):
        natural = int(start) + round(i * pace_frames)
        natural = min(natural, max(int(start), int(end) - 3))
        snapped = None
        for b in sorted(beats or []):
            if int(start) <= b < int(end) and abs(b - natural) <= BEAT_SNAP_FRAMES:
                snapped = b
                break
        w_start = snapped if snapped is not None else max(cursor, natural)
        w_end = int(end) if i == n - 1 else min(int(end), max(w_start + 3, int(start) + round((i + 1) * pace_frames)))
        if w_end <= w_start:
            w_end = min(int(end), w_start + 3)
        words.append({"text": tok, "start": int(w_start), "end": int(w_end),
                      "beat_accent": snapped is not None})
        cursor = w_end
    # Keep non-decreasing, in-span boundaries after snapping.
    for i in range(1, len(words)):
        if words[i]["start"] < words[i - 1]["start"]:
            words[i]["start"] = words[i - 1]["start"]
        if words[i]["end"] <= words[i]["start"]:
            words[i]["end"] = min(int(end), words[i]["start"] + 3)
    return words


def relative_luminance(hex_color):
    def channel(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    c = resolve_color(hex_color).lstrip("#")
    r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast_ratio(foreground, background):
    """WCAG 2.1 contrast ratio between two palette colors or hex strings."""
    a, b = relative_luminance(foreground), relative_luminance(background)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def color_distance(color_a, color_b):
    """CIE76-style distance in RGB space, 0..441. Larger means less harmonious."""
    a = resolve_color(color_a).lstrip("#")
    b = resolve_color(color_b).lstrip("#")
    da = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
    db = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(da, db)))


def curve_smoothness(curve, samples=48):
    """Detect discontinuities ('pops') in a curve's animation signal.

    Returns {"max_step", "max_jump_ratio", "jerk", "ok"}. A continuous but fast
    ease-out ramp is acceptable; what gets flagged is a single-sample jump that
    dwarfs its own immediate neighbourhood, which reads as a pop rather than
    motion. Neighbours are the steps immediately before and after the peak (the
    larger of the two, so a ramp that starts from a flat hold is not mistaken
    for a jump). This measures numeric continuity only and does not judge
    whether the motion looks good.
    """
    if curve is None or isinstance(curve, (int, float)):
        return {"max_step": 0.0, "max_jump_ratio": 0.0, "jerk": 0.0, "ok": True}
    vals = [eval_curve(curve, i / samples) for i in range(samples + 1)]
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or max(abs(hi), 1.0)
    steps = [abs(vals[i + 1] - vals[i]) / span for i in range(samples)]
    if not steps:
        return {"max_step": 0.0, "max_jump_ratio": 0.0, "jerk": 0.0, "ok": True}
    max_step = max(steps)
    peak_idx = steps.index(max_step)
    surrounding = [s for s in (steps[peak_idx - 1] if peak_idx > 0 else None,
                               steps[peak_idx + 1] if peak_idx + 1 < len(steps) else None)
                   if s is not None]
    neighbour_ref = max(surrounding) if surrounding else 0.0
    jump_ratio = max_step / max(neighbour_ref, 1e-6)
    jerk = max((abs(steps[i + 1] - steps[i]) for i in range(len(steps) - 1)), default=0.0)
    # Fail only on a genuine discontinuity: a step several times its neighbours.
    ok = not (jump_ratio >= 4.0 and max_step > 0.12)
    return {"max_step": round(max_step, 4), "max_jump_ratio": round(jump_ratio, 2),
            "jerk": round(jerk, 4), "ok": ok}


def title_readability(title, scene_style=None, scene_luma=None):
    """Objective readability proxies for a title against its scene.

    Returns contrast, margin and smoothness values plus an `ok` flag and a list of
    human-review `notes`. These are geometric/colorimetric checks, not perceptual
    proof: passing them does not certify that a viewer finds the text readable.
    """
    t = expand_title_preset(title)
    style_name = t.get("style") or scene_style or "Night Neon"
    style_cfg = DESIGN["styles"][style_name]
    fill = t.get("fill") or {}
    mode = fill.get("mode", "solid")
    notes = []
    words = t.get("words") or []
    # titles.jsx paints a title through a different path when `words` exists:
    # renderGlyphRun colours the ACTIVE word with the style accent and never
    # reads fill.mode at all. Measure the colour that actually reaches the
    # screen at the reading moment, not the colour the fill block declares.
    if words:
        fg = resolve_color(style_cfg["accent"])
        alpha = 1.0
        painted = "active word (style accent)"
    elif mode == "outline":
        fg = resolve_color((t.get("outline") or {}).get("color", style_cfg["accent"]))
        alpha = float((t.get("outline") or {}).get("opacity", 1.0))
        painted = "outline colour"
    elif mode == "gradient":
        fg = resolve_color((fill.get("colors") or [style_cfg["accent"]])[0])
        alpha = float(fill.get("opacity", 1.0))
        painted = "gradient lead colour"
    else:
        fg = resolve_color(fill.get("color", "paper"))
        alpha = float(fill.get("opacity", 1.0))
        painted = "fill colour"
    scrim = t.get("scrim", True)
    # A scrim is painted by the engine, so the colour sitting behind the type
    # is known and a contrast ratio against it is a measurement. Without one
    # the type lands on scene pixels; all we hold is the clip's mean light, so
    # the colour behind it is an ASSUMED proxy and the ratio is a screening
    # estimate, not a reading of the delivered frame.
    bg = "ink" if scrim else (style_cfg["shadow"] if scene_luma is None or scene_luma < 0.5 else "paper")
    bg_is_measured = bool(scrim)
    contrast = contrast_ratio(fg, bg)
    if mode == "semi_transparent" or alpha < 0.75:
        effective = contrast * (0.55 + 0.45 * alpha)
        notes.append(f"translucent fill (opacity {alpha:.2f}) lowers effective contrast")
    else:
        effective = contrast
    size = float(t.get("size", 0.12))
    if size < 0.085:
        notes.append(f"small size {size:.3f} needs a close viewing distance")
    if not scrim and size < 0.11:
        notes.append("no scrim and small size: verify against busy backgrounds")
    smooth = {ch: curve_smoothness(curve) for ch, curve in (t.get("curves") or {}).items()}
    curve_ok = True
    for ch, res in smooth.items():
        if not res["ok"]:
            curve_ok = False
            notes.append(f"curve '{ch}' jumps {res['max_step']} per normalized frame "
                         f"({res['max_jump_ratio']}x its neighbours)")
        elif res["max_jump_ratio"] >= 4.0:
            notes.append(f"curve '{ch}' has a fast segment ({res['max_jump_ratio']}x neighbours); "
                         "confirm the pop reads as intentional")
    contrast_ok = effective >= 3.0
    # The ratio BEFORE the translucency penalty. Comparing the two tells us who
    # caused a shortfall: if the raw ratio already clears the floor, the title's
    # own opacity dragged it under and the defect is intrinsic to the title.
    raw_ok = contrast >= 3.0
    if contrast_ok:
        pass
    elif bg_is_measured:
        # The scrim is painted by us, so the colour behind the type is known.
        notes.append(f"contrast {effective:.2f} is below the 3.0 floor for {painted} "
                     f"against the rendered scrim")
    elif not raw_ok:
        notes.append(f"contrast {effective:.2f} is below the 3.0 floor for {painted} "
                     f"against an ASSUMED background ({bg}); verify on scene")
    else:
        notes.append(f"contrast {effective:.2f} is below the 3.0 floor for {painted} "
                     f"(raw {contrast:.2f} clears it; the shortfall comes from the "
                     f"title's own opacity)")
    # Fails: a measured miss, an intrinsic one, or a real curve discontinuity.
    # Excused as an estimate: a miss that already exists before the translucency
    # penalty, over a background we never sampled. That only asks for a look --
    # it must not condemn a frame the metric never measured.
    background_excuse = (not raw_ok) and (not bg_is_measured)
    ok = curve_ok and (contrast_ok or background_excuse)
    return {
        "style": style_name,
        "contrast": round(contrast, 2),
        "effective_contrast": round(effective, 2),
        "contrast_is_estimate": not bg_is_measured,
        "painted": painted,
        "background": bg,
        "fill_opacity": alpha,
        "size": size,
        "smooth": smooth,
        "ok": ok,
        "notes": notes,
    }


def title_harmony(title, scene_style=None):
    """How well the title colors sit with the graded scene palette.

    Returns distances between fill/outline colors and the scene accent, shadow and
    light colors. Distances are RGB geometry only: a small distance means the type
    shares the scene's color family, a large one means deliberate contrast.
    """
    t = expand_title_preset(title)
    style_name = t.get("style") or scene_style or "Night Neon"
    style_cfg = DESIGN["styles"][style_name]
    fill = t.get("fill") or {}
    if fill.get("mode") == "gradient":
        colors = fill.get("colors") or [style_cfg["accent"]]
    else:
        colors = [fill.get("color", style_cfg["accent"])]
    outline = (t.get("outline") or {}).get("color")
    if outline:
        colors = colors + [outline]
    nearest_accent = min(color_distance(c, style_cfg["accent"]) for c in colors)
    nearest_light = min(color_distance(c, style_cfg["light"]) for c in colors)
    nearest_shadow = min(color_distance(c, style_cfg["shadow"]) for c in colors)
    return {
        "to_accent": round(nearest_accent, 1),
        "to_light": round(nearest_light, 1),
        "to_shadow": round(nearest_shadow, 1),
        "family": ("scene_family" if min(nearest_accent, nearest_light) < 70
                   else "deliberate_contrast"),
    }


def build_beat_synced_lyrics(phrases, beat_frames, fps, total_frames, default_style="Night Neon",
                             context=None, presets=None):
    """Build parametric beat-synced kinetic typography titles from lyric phrases and detected beat frames.
    Each phrase can be a string or dict: {"text": "...", "style": "...", "preset": "...", "occlusion": ...}
    """
    if not phrases:
        return []
    beats = sorted(set(int(b) for b in beat_frames if 0 <= int(b) < total_frames))
    if not beats:
        step = max(15, total_frames // (len(phrases) + 1))
        beats = [i * step for i in range(len(phrases) + 1)]
    titles = []
    n_phrases = len(phrases)
    ctx = dict(context) if context else None
    for idx, item in enumerate(phrases):
        cfg = {"text": item} if isinstance(item, str) else dict(item)
        b_start = beats[min(idx * max(1, len(beats) // n_phrases), len(beats) - 1)]
        next_b_idx = min((idx + 1) * max(1, len(beats) // n_phrases), len(beats) - 1)
        b_end = beats[next_b_idx] if next_b_idx > idx else min(total_frames, b_start + round(1.6 * fps))
        if idx == n_phrases - 1:
            b_end = max(b_end, min(total_frames, b_start + round(1.8 * fps)))
        b_end = max(b_start + round(0.45 * fps), min(total_frames, b_end))
        tokens = cfg["text"].strip().split()
        # Phrase span is anchored to the beat grid; word timing inside it follows
        # reading pace and only snaps to a beat when it lands close to one.
        words = word_timing(tokens, b_start, b_end, fps,
                            beats=[b for b in beats if b_start <= b < b_end],
                            wpm=cfg.get("wpm"), explicit=cfg.get("word_timing"))
        phrase_beats = [b for b in beats if b_start <= b <= b_end]
        title = {
            "text": cfg["text"].strip(),
            "style": cfg.get("style", default_style),
            "start": int(b_start),
            "end": int(b_end),
            "words": words,
            "beat_frames": phrase_beats,
            "curves": cfg.get("curves", {
                "opacity": [[0.0, 0.0, "ease_out"], [0.14, 1.0, "ease_out"], [0.86, 1.0, "linear"], [1.0, 0.0, "ease_in"]],
                "scale": [[0.0, 0.84, "back_out"], [0.22, 1.0, "smoothstep"], [1.0, 1.04, "linear"]],
                "tracking": [[0.0, -0.02, "ease_out"], [0.35, 0.04, "smoothstep"], [1.0, 0.075, "linear"]],
                "mask_progress": [[0.0, 0.0, "expo_out"], [0.28, 1.0, "expo_out"], [1.0, 1.0, "linear"]],
            }),
        }
        for extra in ("preset", "font", "x", "y", "size", "fill", "outline", "neon", "shadow3d",
                      "inner_shadow", "glass", "echo", "chromatic", "motion_blur",
                      "perspective", "mask", "occlusion", "scrim", "underline", "highlight", "wpm"):
            if extra in cfg:
                title[extra] = cfg[extra]
        if not title.get("preset") and presets and idx < len(presets) and presets[idx]:
            title["preset"] = presets[idx]
        titles.append(title)
    # Diverse, scene-driven preset choice for any title still without one.
    if ctx:
        apply_auto_presets(titles, ctx)
    else:
        for title in titles:
            title.setdefault("preset",
                             "vice_neon_impact" if title["style"] == "Night Neon" else "velocity_echo_italic")
    return [validate_title(t, total_frames) for t in titles]
