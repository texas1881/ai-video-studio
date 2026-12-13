import React, {useEffect, useState} from 'react';
import {
  AbsoluteFill,
  Composition,
  registerRoot,
  useCurrentFrame,
  useVideoConfig,
  staticFile,
  delayRender,
  continueRender,
  cancelRender,
} from 'remotion';
import design from './design.json';

const clamp = (x, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, x));

const EASINGS = {
  linear: t => t,
  smoothstep: t => t * t * (3 - 2 * t),
  ease_in: t => t * t * t,
  ease_out: t => 1 - (1 - t) ** 3,
  ease_in_out: t => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2),
  expo_out: t => (t >= 1 ? 1 : 1 - Math.pow(2, -10 * t)),
  back_out: t => 1 + 2.70158 * Math.pow(t - 1, 3) + 1.70158 * Math.pow(t - 1, 2),
  elastic_out: t =>
    t <= 0 ? 0 : t >= 1 ? 1 : Math.pow(2, -10 * t) * Math.sin((t * 10 - 0.75) * ((2 * Math.PI) / 3)) + 1,
};

function resolveColor(nameOrHex, fallback = 'paper') {
  if (!nameOrHex) return design.palette[fallback] || '#F5F7FF';
  if (design.palette[nameOrHex]) return design.palette[nameOrHex];
  return nameOrHex;
}

function hexToRgba(hex, alpha = 1) {
  const clean = hex.replace('#', '');
  const full = clean.length === 3 ? clean.split('').map(c => c + c).join('') : clean.slice(0, 6);
  const num = parseInt(full, 16);
  const r = (num >> 16) & 255;
  const g = (num >> 8) & 255;
  const b = num & 255;
  return `rgba(${r},${g},${b},${clamp(alpha, 0, 1).toFixed(3)})`;
}

function evalCurve(spec, u, fallback = 0) {
  if (spec === undefined || spec === null) return fallback;
  if (typeof spec === 'number') return spec;
  if (!Array.isArray(spec) || spec.length === 0) return fallback;
  if (spec.length === 1) return Array.isArray(spec[0]) ? Number(spec[0][1]) : Number(spec[0]);
  const t = clamp(u, 0, 1);
  if (t <= spec[0][0]) return Number(spec[0][1]);
  if (t >= spec[spec.length - 1][0]) return Number(spec[spec.length - 1][1]);
  for (let i = 0; i < spec.length - 1; i++) {
    const [t0, v0, easeName] = spec[i];
    const [t1, v1] = spec[i + 1];
    if (t >= t0 && t <= t1) {
      const fn = EASINGS[easeName || 'smoothstep'] || EASINGS.smoothstep;
      const local = (t - t0) / Math.max(1e-6, t1 - t0);
      return Number(v0) + (Number(v1) - Number(v0)) * fn(local);
    }
  }
  return Number(spec[spec.length - 1][1]);
}

function expandPreset(raw) {
  const preset = raw.preset && design.typography_presets ? design.typography_presets[raw.preset] : null;
  if (!preset) return raw;
  const merged = {...preset};
  for (const [k, v] of Object.entries(raw)) {
    if (v && typeof v === 'object' && !Array.isArray(v) && merged[k] && typeof merged[k] === 'object') {
      merged[k] = {...merged[k], ...v};
    } else {
      merged[k] = v;
    }
  }
  return merged;
}

function computeMaskStyle(maskCfg, progress) {
  if (!maskCfg || !maskCfg.type || maskCfg.type === 'none') return {};
  const p = clamp(progress, 0, 1);
  if (p >= 0.995) return {};
  const feather = clamp(maskCfg.feather ?? 0.14, 0.01, 0.45);
  const pct = (p * 100).toFixed(2);
  const soft = (Math.min(1, p + feather) * 100).toFixed(2);
  switch (maskCfg.type) {
    case 'wipe_right':
      return {
        WebkitMaskImage: `linear-gradient(90deg, rgba(0,0,0,1) ${pct}%, rgba(0,0,0,0) ${soft}%)`,
        maskImage: `linear-gradient(90deg, rgba(0,0,0,1) ${pct}%, rgba(0,0,0,0) ${soft}%)`,
      };
    case 'wipe_left':
      return {
        WebkitMaskImage: `linear-gradient(270deg, rgba(0,0,0,1) ${pct}%, rgba(0,0,0,0) ${soft}%)`,
        maskImage: `linear-gradient(270deg, rgba(0,0,0,1) ${pct}%, rgba(0,0,0,0) ${soft}%)`,
      };
    case 'wipe_up':
      return {
        WebkitMaskImage: `linear-gradient(0deg, rgba(0,0,0,1) ${pct}%, rgba(0,0,0,0) ${soft}%)`,
        maskImage: `linear-gradient(0deg, rgba(0,0,0,1) ${pct}%, rgba(0,0,0,0) ${soft}%)`,
      };
    case 'wipe_down':
      return {
        WebkitMaskImage: `linear-gradient(180deg, rgba(0,0,0,1) ${pct}%, rgba(0,0,0,0) ${soft}%)`,
        maskImage: `linear-gradient(180deg, rgba(0,0,0,1) ${pct}%, rgba(0,0,0,0) ${soft}%)`,
      };
    case 'center_split': {
      const half = ((1 - p) * 50).toFixed(2);
      return {clipPath: `inset(0 ${half}% 0 ${half}%)`};
    }
    case 'diagonal_slash':
      return {
        WebkitMaskImage: `linear-gradient(125deg, rgba(0,0,0,1) ${pct}%, rgba(0,0,0,0) ${soft}%)`,
        maskImage: `linear-gradient(125deg, rgba(0,0,0,1) ${pct}%, rgba(0,0,0,0) ${soft}%)`,
      };
    case 'iris':
      return {
        WebkitMaskImage: `radial-gradient(circle at 50% 50%, rgba(0,0,0,1) ${pct}%, rgba(0,0,0,0) ${soft}%)`,
        maskImage: `radial-gradient(circle at 50% 50%, rgba(0,0,0,1) ${pct}%, rgba(0,0,0,0) ${soft}%)`,
      };
    default:
      return {};
  }
}

function buildDropShadowFilter({size, styleCfg, neon, shadow3d, innerShadow, beatPulse, depthBoost = 1}) {
  const filters = [];
  if (innerShadow) {
    const ic = hexToRgba(resolveColor(innerShadow.color || 'paper'), innerShadow.opacity ?? 0.65);
    filters.push(`drop-shadow(0px -1.5px 1px ${ic})`);
  }
  if (shadow3d && (shadow3d.depth ?? 0) > 0) {
    const depth = Math.min(14, Math.max(1, Math.round((shadow3d.depth ?? 6) * depthBoost)));
    const angle = ((shadow3d.angle ?? 135) * Math.PI) / 180;
    const ux = Math.cos(angle);
    const uy = Math.sin(angle);
    const baseColor = resolveColor(shadow3d.color || 'ink');
    const rimColor = resolveColor(shadow3d.rim || styleCfg.shadow);
    const steps = Math.min(6, depth);
    for (let s = 1; s <= steps; s++) {
      const dist = (s / steps) * depth * 1.15;
      const c = s === Math.ceil(steps * 0.5) ? rimColor : baseColor;
      filters.push(`drop-shadow(${(ux * dist).toFixed(1)}px ${(uy * dist).toFixed(1)}px 0px ${c})`);
    }
    filters.push(`drop-shadow(${(ux * (depth + 3)).toFixed(1)}px ${(uy * (depth + 3)).toFixed(1)}px ${(size * 0.08).toFixed(1)}px rgba(7,11,23,0.88))`);
  } else {
    filters.push(`drop-shadow(0px 2px ${(size * 0.06).toFixed(1)}px ${design.palette.ink})`);
  }
  if (neon && (neon.radius ?? 0) > 0) {
    const primary = resolveColor(neon.color || styleCfg.accent);
    const secondary = resolveColor(neon.secondary || styleCfg.light);
    const mult = (neon.intensity ?? 1) * (neon.pulse_on_beat ? 1 + 0.42 * beatPulse : 1);
    const r = Math.min(36, (neon.radius ?? 20) * mult);
    filters.push(`drop-shadow(0px 0px ${(r * 0.25).toFixed(1)}px ${hexToRgba(primary, 0.95)})`);
    filters.push(`drop-shadow(0px 0px ${(r * 0.58).toFixed(1)}px ${hexToRgba(secondary, 0.78)})`);
  }
  return filters.join(' ');
}

function resolveFontForChar(char, primaryFont, fallbackFont) {
  if (primaryFont.missing_turkish_glyphs && primaryFont.missing_turkish_glyphs.includes(char)) {
    return fallbackFont;
  }
  return primaryFont;
}

function Titles({titles, beat_frames = []}) {
  const f = useCurrentFrame();
  const {width, height, fps} = useVideoConfig();
  const [ready] = useState(() => delayRender('Load local kinetic typography fonts'));

  useEffect(() => {
    Promise.all(
      Object.values(design.fonts).map(async ({path, family, weight, style}) => {
        const face = new FontFace(family, `url("${staticFile(path)}")`, {
          weight: String(weight || 400),
          style: style || 'normal',
        });
        document.fonts.add(await face.load());
      })
    )
      .then(() => continueRender(ready))
      .catch(cancelRender);
  }, [ready]);

  return (
    <AbsoluteFill>
      {titles.map((rawTitle, idx) => {
        const t = expandPreset(rawTitle);
        if (f < t.start || f >= t.end) return null;

        const styleCfg = design.styles[t.style] || design.styles['Night Neon'];
        const primaryFont = design.fonts[t.font || styleCfg.font] || design.fonts.display;
        const fallbackFont = design.fonts[primaryFont.fallback || 'accent'] || design.fonts.accent;
        const accentHex = resolveColor(styleCfg.accent);
        const lightHex = resolveColor(styleCfg.light);

        const spanFrames = Math.max(1, t.end - t.start);
        const u = clamp((f - t.start) / spanFrames, 0, 1);
        const age = (f - t.start) / fps;
        const life = spanFrames / fps;

        const activeBeats = t.beat_frames || beat_frames || [];
        let beatPulse = 0;
        for (const bf of activeBeats) {
          const dist = Math.abs(f - bf);
          if (dist <= 4) {
            beatPulse = Math.max(beatPulse, Math.pow(1 - dist / 4.5, 2));
          }
        }

        const curves = t.curves || {};
        const defaultExit = clamp((life - age) / Math.min(0.24, life * 0.18));
        const reveal = Math.min(0.42, life * 0.32);
        const introProgress = 1 - Math.pow(1 - clamp(age / reveal), 4);

        const opacityVal = curves.opacity !== undefined ? evalCurve(curves.opacity, u, 1) : defaultExit;
        const scaleVal = (curves.scale !== undefined ? evalCurve(curves.scale, u, 1) : 1) * (1 + (t.beat_scale_pulse ?? 0.035) * beatPulse);
        const rotVal = curves.rotation !== undefined ? evalCurve(curves.rotation, u, 0) : 0;
        // x/y curves are offsets from the title's anchor, so a preset can add drift
        // without ever overriding the composed position the user chose.
        const posX = (t.x ?? 0.105) + (curves.x !== undefined ? evalCurve(curves.x, u, 0) : 0);
        const posY = (t.y ?? 0.6) + (curves.y !== undefined ? evalCurve(curves.y, u, 0) : 0);
        const trackingEm = curves.tracking !== undefined ? evalCurve(curves.tracking, u, t.tracking ?? 0.02) : (t.tracking ?? 0.02);
        const blurPx = curves.blur !== undefined ? Math.max(0, evalCurve(curves.blur, u, 0)) : 0;

        const chars = Array.from(t.text);
        const unit = Math.min(width, height);
        const available = width * (t.anchor_center ? .76 : Math.max(0.25, 0.92 - posX));
        const size = Math.min(unit * (t.size ?? 0.14), available / Math.max(1, chars.length * ((t.width_factor??.76) + Math.max(0, trackingEm))));
        const charDelay = Math.min(0.036, (life * 0.24) / Math.max(1, chars.length));

        const fillCfg = t.fill || {mode: 'solid', color: 'paper', opacity: 1};
        const fillOpacity = clamp(fillCfg.opacity ?? 1, 0, 1);
        // Semi-transparent fills must be composited once at group level. Painting
        // every glyph at 0.7 alpha double-composites wherever italic glyph inks
        // overlap, which showed up as light wedge artifacts inside the letters.
        const isSemiGroup = fillCfg.mode === 'semi_transparent' || fillCfg.mode === 'glass_fill';
        const isGradientGroup = fillCfg.mode === 'gradient';
        // Gradient spans used to be faded per glyph; do that at group level too.
        const groupOpacity = (isSemiGroup || isGradientGroup) ? clamp(fillOpacity, 0, 1) : 1;
        const gradAngle = curves.gradient_angle !== undefined ? evalCurve(curves.gradient_angle, u, fillCfg.angle ?? 110) : (fillCfg.angle ?? 110);
        const gradColors = (fillCfg.colors || ['paper', styleCfg.accent, styleCfg.light]).map(c => resolveColor(c));
        const gradientCss = `linear-gradient(${gradAngle.toFixed(1)}deg, ${gradColors.join(', ')})`;

        const outlineCfg = t.outline || {};
        const strokeWidth = curves.stroke_width !== undefined
          ? evalCurve(curves.stroke_width, u, outlineCfg.width ?? 0)
          : (outlineCfg.width ?? (fillCfg.mode === 'outline' ? 2.6 : 0));
        const strokeColor = hexToRgba(resolveColor(outlineCfg.color || styleCfg.accent), outlineCfg.opacity ?? 0.95);

        const shadowBoost = curves.shadow_depth !== undefined ? evalCurve(curves.shadow_depth, u, 1) : 1;
        const shade=(t.shade_passes||[]).map(({distance,angle,softness,opacity})=>{
          const a=angle*Math.PI/180,d=distance*unit/1800;
          // Soft shadows hug the glyph alpha; blur is capped hard so stacked passes
          // cannot merge into a heavy black plate around the word.
          return `drop-shadow(${d*Math.sin(a)}px ${-d*Math.cos(a)}px ${Math.min(softness*.22,16)*unit/1080}px rgba(7,11,23,${opacity}))`;
        }).join(' ');
        const dropFilterCss = shade+' '+buildDropShadowFilter({
          size,
          styleCfg,
          neon: t.neon,
          shadow3d: t.shadow3d,
          innerShadow: t.inner_shadow,
          beatPulse,
          depthBoost: shadowBoost,
        });

        const persp = t.perspective || {};
        const rx = curves.perspective_rx !== undefined ? evalCurve(curves.perspective_rx, u, persp.rotate_x ?? 0) : (persp.rotate_x ?? 0);
        const ry = curves.perspective_ry !== undefined ? evalCurve(curves.perspective_ry, u, persp.rotate_y ?? 0) : (persp.rotate_y ?? 0);
        const rz = persp.rotate_z ?? 0;
        const skewX = persp.skew_x ?? 0;
        const skewY = persp.skew_y ?? 0;
        const perspDist = persp.distance ?? 900;

        const maskProgress = curves.mask_progress !== undefined ? evalCurve(curves.mask_progress, u, introProgress) : introProgress;
        const maskStyle = computeMaskStyle(t.mask, maskProgress);

        const motionBlur = t.motion_blur;
        const mbSamples = motionBlur ? Math.min(7, Math.max(1, motionBlur.samples ?? 4)) : 1;
        const mbStrength = motionBlur
          ? (motionBlur.strength ?? 8) * Math.max(0.0, 1 - introProgress * 0.92 + beatPulse * 0.35)
          : 0;
        const mbAngle = ((motionBlur?.angle ?? 0) * Math.PI) / 180;

        const unitStyle=(index,transform,opacity,blur=0)=>{
          const cfg=t.units?.[index] || {};
          const get=(name,fallback=0)=>evalCurve(cfg[name],u,fallback);
          const dy=get('y')+get('wave')*Math.sin(u*2*Math.PI+index*.84);
          const px=blur+get('blur');
          let visibility=1;
          if(t.selector_windows){
            const pos=(index+.5)/(t.words?.length||chars.length);
            const ramp=([a,b])=>{const x=clamp(2*(u-a)/(b-a)-pos+.5);return x*x*(3-2*x)};
            visibility=ramp(t.selector_windows[0])*(1-ramp(t.selector_windows[1]));
          }
          const split=get('chromatic_offset');
          return {
            opacity:clamp(opacity*get('opacity',1)*visibility,0,1),
            transform:`${transform} translate(${get('x')}em,${dy}em) rotate(${get('rotation')}deg) scale(${get('scale',1)})`,
            filter:px>.15?`blur(${px}px)`:undefined,
            ...(cfg.tracking!==undefined?{letterSpacing:`${get('tracking')}em`}:{}),
            ...(cfg.stroke_width!==undefined?{WebkitTextStrokeWidth:`${get('stroke_width')}px`}:{}),
            ...(cfg.shadow_depth!==undefined?{textShadow:`0 ${get('shadow_depth')}px 3px #070b17`}:{}),
            ...(split?{textShadow:`${split}px 0 #35d6ff66,${-split}px 0 #ff4fd866`}:{}),
            ...(cfg.gradient_angle!==undefined?{backgroundImage:`linear-gradient(${get('gradient_angle')}deg,${gradColors.join(',')})`,WebkitBackgroundClip:'text',WebkitTextFillColor:'transparent'}:{}),
          };
        };
        const renderGlyphRun = (overrideStyle = {}) => {
          if (Array.isArray(t.words) && t.words.length > 0) {
            return t.words.map((w, wIdx) => {
              const active = f >= w.start && f < w.end;
              const passed = f >= w.end;
              const wSpan = Math.max(1, w.end - w.start);
              const wProg = active ? clamp((f - w.start) / Math.min(8, wSpan), 0, 1) : passed ? 1 : 0;
              const wordPop = active ? 1 + 0.14 * Math.sin(Math.PI * clamp((f - w.start) / wSpan, 0, 1)) : 1;
              // The active word is the emphasis unit, the same role `isHi` plays
              // on the char path below: it takes the accent and bypasses the fill
              // mode. Every OTHER word must still receive the preset's fill
              // treatment. Returning early here used to drop gradient, outline and
              // semi_transparent fills -- plus the echo `stroke` override --
              // whenever `words` was present, so those presets lost their identity
              // exactly in the lyric runs where they are meant to appear.
              const isGradientW = fillCfg.mode === 'gradient' && !overrideStyle.forceColor && !active;
              const isHollowW = fillCfg.mode === 'outline' && !overrideStyle.forceColor && !active;
              const isSemiW =
                (fillCfg.mode === 'semi_transparent' || fillCfg.mode === 'glass_fill') &&
                !overrideStyle.forceColor &&
                !active;
              const wordBase = resolveColor(fillCfg.color || 'paper');
              const wordColor = overrideStyle.forceColor
                ? overrideStyle.forceColor
                : active
                ? accentHex
                : isHollowW
                ? hexToRgba(wordBase, fillCfg.opacity ?? 0.12)
                : isSemiW
                ? hexToRgba(wordBase, Math.min(0.68, fillOpacity))
                : isGradientW
                ? 'transparent'
                : passed
                ? wordBase
                : hexToRgba(wordBase, 0.44);
              return (
                <span
                  key={wIdx}
                  style={{
                    display: 'inline-block',
                    marginRight: `${(0.28 + trackingEm).toFixed(3)}em`,
                    color: wordColor,
                    backgroundImage: isGradientW ? gradientCss : undefined,
                    WebkitBackgroundClip: isGradientW ? 'text' : undefined,
                    backgroundClip: isGradientW ? 'text' : undefined,
                    WebkitTextFillColor: isGradientW ? 'transparent' : undefined,
                    WebkitTextStroke:
                      overrideStyle.stroke ||
                      (strokeWidth > 0 ? `${strokeWidth.toFixed(2)}px ${strokeColor}` : undefined),
                    ...unitStyle(wIdx,`translateY(${((1-wProg)*size*.24).toFixed(1)}px) scale(${wordPop.toFixed(3)})`,(passed||active?1:.42)*(overrideStyle.opacityMult??1),blurPx),
                  }}
                >
                  {w.text}
                </span>
              );
            });
          }

          return chars.map((c, j) => {
            const k = t.stagger===false?1:1 - Math.pow(1 - clamp((age - j * charDelay) / reveal), 4);
            const charFont = resolveFontForChar(c, primaryFont, fallbackFont);
            const tilt = t.style === 'Sunset Heat' ? (k - 1) * 8 : 0;
            const isHi = j === t.highlight;
            const isGradient = fillCfg.mode === 'gradient' && !overrideStyle.forceColor && !isHi;
            const isHollow = fillCfg.mode === 'outline' && !overrideStyle.forceColor;
            const isSemi = fillCfg.mode === 'semi_transparent' || fillCfg.mode === 'glass_fill';
            const charColor = overrideStyle.forceColor
              ? overrideStyle.forceColor
              : isHi
              ? accentHex
              : isHollow
              ? hexToRgba(resolveColor(fillCfg.color || 'paper'), fillCfg.opacity ?? 0.12)
              : isSemi
              ? resolveColor(fillCfg.color || 'paper')
              : hexToRgba(resolveColor(fillCfg.color || 'paper'), fillOpacity);

            return (
              <span
                key={j}
                style={{
                  display: 'inline-block',
                  fontFamily: `"${charFont.family}", "${fallbackFont.family}", sans-serif`,
                  fontWeight: charFont.weight,
                  fontStyle: charFont.style || 'normal',
                  letterSpacing: `${trackingEm.toFixed(3)}em`,
                  backgroundImage: isGradient ? gradientCss : undefined,
                  WebkitBackgroundClip: isGradient ? 'text' : undefined,
                  backgroundClip: isGradient ? 'text' : undefined,
                  WebkitTextFillColor: isGradient ? 'transparent' : undefined,
                  color: isGradient ? 'transparent' : charColor,
                  WebkitTextStroke:
                    overrideStyle.stroke ||
                    (strokeWidth > 0 ? `${strokeWidth.toFixed(2)}px ${strokeColor}` : undefined),
                  ...unitStyle(j,`translate(${((1-k)*size*.12).toFixed(1)}px, ${((1-k)*size*.85).toFixed(1)}px) rotate(${tilt.toFixed(2)}deg)`,k*(overrideStyle.opacityMult??1),(1-k)*size*.032+blurPx),
                }}
              >
                {c}
              </span>
            );
          });
        };

        const echoes = [];
        if (t.echo && (t.echo.count ?? 0) > 0) {
          const count = Math.min(12, Math.max(0, t.echo.count));
          const edx = t.echo.dx ?? -14;
          const edy = t.echo.dy ?? 4;
          const sStep = t.echo.scale_step ?? -0.025;
          const decay = t.echo.decay ?? 0.56;
          const echoColor = resolveColor(t.echo.color || styleCfg.accent);
          for (let e = count; e >= 1; e--) {
            const eAlpha = Math.pow(decay, e);
            const eScale = Math.max(0.4, 1 + sStep * e);
            echoes.push(
              <div
                key={`echo-${e}`}
                style={{
                  position: 'absolute',
                  inset: 0,
                  pointerEvents: 'none',
                  transform: `translate(${(edx * e).toFixed(1)}px, ${(edy * e).toFixed(1)}px) scale(${eScale.toFixed(3)})`,
                  opacity: eAlpha,
                  whiteSpace: 'pre',
                }}
              >
                {renderGlyphRun({
                  forceColor: t.echo.stroke_only ? 'transparent' : hexToRgba(echoColor, eAlpha),
                  stroke: `1.8px ${hexToRgba(echoColor, eAlpha)}`,
                })}
              </div>
            );
          }
        }

        const mbGhosts = [];
        if (mbSamples > 1 && mbStrength > 0.4) {
          for (let s = 1; s < mbSamples; s++) {
            const frac = (s / mbSamples) * mbStrength;
            const gAlpha = 0.22 * (1 - s / mbSamples);
            mbGhosts.push(
              <div
                key={`mb-${s}`}
                style={{
                  position: 'absolute',
                  inset: 0,
                  pointerEvents: 'none',
                  transform: `translate(${(-Math.cos(mbAngle) * frac).toFixed(2)}px, ${(-Math.sin(mbAngle) * frac).toFixed(2)}px)`,
                  opacity: gAlpha,
                  whiteSpace: 'pre',
                }}
              >
                {renderGlyphRun({forceColor: resolveColor('paper')})}
              </div>
            );
          }
        }

        const chrom = t.chromatic;
        const chromOffset = chrom
          ? (curves.chromatic_offset !== undefined
              ? evalCurve(curves.chromatic_offset, u, chrom.offset ?? 3)
              : (chrom.offset ?? 3)) * (chrom.pulse_on_beat ? 1 + 0.75 * beatPulse : 1)
          : 0;
        const chromAngle = ((chrom?.angle ?? 0) * Math.PI) / 180;
        const cdx = Math.cos(chromAngle) * chromOffset;
        const cdy = Math.sin(chromAngle) * chromOffset;

        const glass = t.glass;
        const glassTint = glass ? resolveColor(glass.tint || styleCfg.light) : lightHex;

        return (
          <div
            key={idx}
            style={{
              position: 'absolute',
              left: width * posX,
              top: height * posY,
              ...(t.anchor_center ? {translate:'-50% -50%',width:'max-content'} : {}),
              opacity: clamp(opacityVal, 0, 1),
              perspective: `${perspDist}px`,
              transformStyle: 'preserve-3d',
              transform: `translateY(${(-size * 0.22 * Math.pow(1 - clamp(opacityVal, 0, 1), 2)).toFixed(1)}px) scale(${scaleVal.toFixed(4)}) rotate(${rotVal.toFixed(2)}deg) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg) rotateZ(${rz.toFixed(2)}deg) skew(${skewX.toFixed(2)}deg, ${skewY.toFixed(2)}deg)`,
              fontFamily: `"${primaryFont.family}", "${fallbackFont.family}", sans-serif`,
              fontSize: size,
              fontWeight: primaryFont.weight,
              fontStyle: primaryFont.style || 'normal',
              lineHeight: 1.22,
              whiteSpace: 'pre',
              ...maskStyle,
            }}
          >
            {t.scrim !== false && !glass?.enabled && (
              <div
                style={{
                  position: 'absolute',
                  inset: '-.36em -.95em -.4em -.95em',
                  zIndex: -2,
                  opacity: introProgress * 0.68,
                  // farthest-side makes the gradient reach zero exactly at the box
                  // edge; farthest-corner left a visible rectangular boundary.
                  background: `radial-gradient(ellipse farthest-side at center, ${hexToRgba(design.palette.ink, 0.62)} 0%, ${hexToRgba(design.palette.ink, 0.24)} 55%, transparent 100%)`,
                }}
              />
            )}

            {glass?.enabled && (
              <div
                style={{
                  position: 'absolute',
                  inset: `-${glass.padding_y ?? 0.18}em -${glass.padding_x ?? 0.36}em`,
                  zIndex: -1,
                  borderRadius: `${glass.radius ?? 14}px`,
                  background: `linear-gradient(135deg, ${hexToRgba(design.palette.paper, (glass.opacity ?? 0.22) * 1.15)} 0%, ${hexToRgba(glassTint, glass.opacity ?? 0.22)} 52%, ${hexToRgba(design.palette.ink, (glass.opacity ?? 0.22) * 1.35)} 100%)`,
                  border: `1.5px solid ${hexToRgba(glassTint, glass.border_opacity ?? 0.55)}`,
                  boxShadow: `inset 0 1.5px 2px ${hexToRgba(design.palette.paper, glass.highlight ?? 0.65)}, inset 0 -2px 6px ${hexToRgba(design.palette.ink, 0.55)}, 0 10px 28px ${hexToRgba(design.palette.ink, 0.65)}`,
                }}
              />
            )}

            <div
              style={{
                position: 'relative',
                padding: '0 .12em',
                marginLeft: '-.12em',
                filter: dropFilterCss,
              }}
            >
              {echoes}
              {mbGhosts}

              {chromOffset > 0.25 && (
                <>
                  <div
                    style={{
                      position: 'absolute',
                      inset: 0,
                      pointerEvents: 'none',
                      transform: `translate(${(-cdx).toFixed(2)}px, ${(-cdy).toFixed(2)}px)`,
                      opacity: 0.72,
                    }}
                  >
                    {renderGlyphRun({forceColor: hexToRgba(resolveColor('pink'), 0.88)})}
                  </div>
                  <div
                    style={{
                      position: 'absolute',
                      inset: 0,
                      pointerEvents: 'none',
                      transform: `translate(${cdx.toFixed(2)}px, ${cdy.toFixed(2)}px)`,
                      opacity: 0.72,
                    }}
                  >
                    {renderGlyphRun({forceColor: hexToRgba(resolveColor('cyan'), 0.88)})}
                  </div>
                </>
              )}

              <div style={{position: 'relative', opacity: groupOpacity}}>{renderGlyphRun()}</div>
            </div>

            {t.underline !== false && (
              <div
                style={{
                  marginTop: `${Math.max(2, size * 0.04).toFixed(1)}px`,
                  height: Math.max(2, unit * 0.0055),
                  width: size * 1.22 * introProgress,
                  background: fillCfg.mode === 'gradient' ? gradientCss : accentHex,
                  boxShadow: t.neon || t.style === 'Night Neon' ? `0 0 ${size * 0.18}px ${accentHex}` : undefined,
                }}
              />
            )}
          </div>
        );
      })}
    </AbsoluteFill>
  );
}

const Root = () => (
  <Composition
    id="Typography"
    component={Titles}
    durationInFrames={30}
    fps={30}
    width={1920}
    height={1080}
    defaultProps={{titles: [], beat_frames: []}}
    calculateMetadata={({props}) => ({
      width: props.width,
      height: props.height,
      fps: props.fps,
      durationInFrames: props.frames,
    })}
  />
);
registerRoot(Root);
