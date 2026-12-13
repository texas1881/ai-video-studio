"""Inert scene XML -> reviewed timeline patch. No project containers or media IO.

Effect conversion is deliberately narrow: only families whose behaviour we can
represent honestly in the local timeline schema are converted (shake/oscillation
-> title motion curves, rgb separation -> chromatic offset, glow -> neon, blur ->
blur curve), and only on text layers the renderer can actually draw. Everything
else is inventoried with its real numeric parameters and stays reference-only.
Nothing in an XML file is ever executed.
"""
from pathlib import Path
import hashlib
import math
import re
import xml.etree.ElementTree as ET
import numpy as np
from edit import bezier
from common import ROOT

# Property names as declared by Alight Motion / documented by the MIT schema repo.
SHAKE_IDS = {
    "com.alightcreative.effects.shake2", "com.alightcreative.effects.shake",
    "com.alightcreative.effects.oscillate", "com.alightcreative.effects.oscillate2",
    "com.alightcreative.effects.oscillate3",
}
GLOW_IDS = {
    "com.alightcreative.effects.glow", "com.alightcreative.effects.lightglow",
    "com.alightcreative.effects.darkglow", "com.alightcreative.effects.softglow",
    "com.alightcreative.effects.edgeglow", "com.alightcreative.effects.glowscan",
    "absent.softglow",
}
CHROMA_IDS = {"com.alightcreative.effects.rgbsep"}
BLUR_IDS = {"com.alightcreative.effects.gaussianblur", "com.alightcreative.effects.blur"}


def effect_props(node, canvas_w, canvas_h):
    """Static and keyed effect properties as scalars or normalized [t,v] curves."""
    out = {}
    for prop in node.findall("property"):
        name = prop.get("name")
        if not name or not re.fullmatch("[A-Za-z0-9_ -]{1,40}", name):
            raise ValueError("Invalid effect property name")
        kind = prop.get("type", "float")
        if kind not in ("float", "int", "vec2", "bool"):
            out[name] = {"unsupported_type": kind}
            continue
        if len(prop):
            channel = curve(prop)
            out[name] = [round(float(v), 6) for v in np.interp(
                np.linspace(0, 1, 13), [p[0] for p in channel], [p[1] for p in channel])]
        elif "value" in prop.attrib:
            values = [number(v) for v in prop.attrib["value"].split(",")]
            out[name] = values[0] if len(values) == 1 else values
        else:
            out[name] = None
    return out


def _at(spec, u):
    if spec is None:
        return 0.0
    if isinstance(spec, (int, float)):
        return float(spec)
    if isinstance(spec, list) and spec and isinstance(spec[0], (int, float)):
        return float(np.interp(u, np.linspace(0, 1, len(spec)), spec))
    return 0.0


def convert_effect(effect_id, props, span_frames, fps, w, h):
    """Map a reviewed effect family onto local title channels. Returns None when
    the effect cannot be represented; the caller then keeps it as metadata."""
    if effect_id in SHAKE_IDS:
        mag = props.get("mag", props.get("magnitude", 0))
        freq = props.get("freq", props.get("speed", 3))
        angle = props.get("angle", 0)
        phase = props.get("phase", 0)
        if isinstance(mag, dict) or max(abs(_at(mag, u)) for u in np.linspace(0, 1, 5)) > max(w, h):
            raise ValueError("Shake magnitude out of canvas")
        duration = span_frames / fps
        # A keyframe curve can only carry so many oscillations: sample at 65 keys
        # (8 per cycle) and clamp the frequency to that grid instead of aliasing.
        n = 65
        cap_hz = 8.0 / max(duration, 1e-3)
        keys = {"x": [], "y": []}
        angle_phase = 0.0
        for i in range(n):
            u = i / (n - 1)
            if i:
                angle_phase += 2 * math.pi * min(_at(freq, u), cap_hz) * duration / (n - 1)
            m = _at(mag, u)
            a = math.radians(_at(angle, u))
            osc = math.sin(angle_phase + _at(phase, u))
            keys["x"].append([round(u, 6), round(m * math.cos(a) * osc / w, 6), "linear"])
            keys["y"].append([round(u, 6), round(m * math.sin(a) * osc / h, 6), "linear"])
        return ("motion", keys,
                f"amplitude, angle and phase integrated over {n} keys; frequency clamped to "
                f"{cap_hz:.2f} Hz by the motion grid; seed/slack/evolution noise is not reproduced")
    if effect_id in GLOW_IDS:
        radius = _at(props.get("radius", props.get("spread", props.get("strength", 24))), .5)
        strength = _at(props.get("intensity", props.get("strength", props.get("blend", 1))), .5)
        return ("neon", {"radius": round(min(60.0, max(6.0, radius)), 2),
                         "intensity": round(min(1.8, max(0.5, .7 + strength * .6)), 3)},
                "glow radius/intensity mapped to two drop-shadow halos; "
                "glow colour, threshold and blend mode stay in the source effect")
    if effect_id in CHROMA_IDS:
        strength = _at(props.get("strength", props.get("mag", 4)), .5)
        return ("chromatic", {"offset": round(min(30.0, max(0.0, strength)), 3)},
                "channel offset only; angle, mode and centerChannel are not reproduced")
    if effect_id in BLUR_IDS:
        strength = _at(props.get("strength", props.get("amount", 4)), .5)
        return ("blur", [[0, round(min(32.0, max(0.0, strength * .35)), 3)],
                         [1, round(min(32.0, max(0.0, strength * .35)), 3)]],
                "uniform blur curve; blur type and quality differ from AE")
    return None


def number(value):
    v=float(value)
    if not math.isfinite(v) or abs(v)>1e8: raise ValueError("Invalid numeric attribute")
    return v


def curve(node,axis=0,factor=1,offset=0):
    def scalar(value):
        values=[number(v) for v in value.split(",")]
        if axis>=len(values): raise ValueError("Missing component")
        return values[axis]*factor+offset
    if "value" in node.attrib:
        if len(node): raise ValueError("Ambiguous static and keyed property")
        return scalar(node.attrib["value"])
    keys=node.findall("kf")
    if not 1<=len(keys)<=128: raise ValueError("Invalid key count")
    result=[]
    for i,key in enumerate(keys):
        t=number(key.attrib["t"])
        v=scalar(key.attrib["v"])
        if not 0<=t<=1 or (result and result[-1][0]>=t): raise ValueError("Unordered keys")
        result.append([t,v,"linear"])
        easing=key.get("e","linear").split()
        if easing!=["linear"]:
            if len(easing)!=5 or easing[0]!="cubicBezier": raise ValueError("Unsupported easing")
            control=list(map(number,easing[1:]))
            x=np.arange(1,25)/25
            y=bezier(x,control)
            if i+1<len(keys):
                delta=number(keys[i+1].attrib["t"])-t
                dv=scalar(keys[i+1].attrib["v"])-v
                result.extend([[float(t+a*delta),float(v+b*dv),"linear"] for a,b in zip(x,y)])
    return result


def parse(raw,plan):
    if len(raw)>1024*1024: raise ValueError("XML exceeds 1 MiB")
    text=raw.decode("utf-8-sig")
    # Comments are inert and allowed; declarations that can change parsing are not.
    if "\0" in text or re.search(r"<!DOCTYPE|<!ENTITY|<!ELEMENT|<!ATTLIST|<\?(?!xml\s)",text,re.I):
        raise ValueError("DTD, entities, directives and markup declarations forbidden")
    parser=ET.XMLPullParser(["start","end"])
    depth=count=key_count=0
    root=None
    for i in range(0,len(text),4096):
        parser.feed(text[i:i+4096])
        for event,node in parser.read_events():
            if event=="end":
                depth-=1
                continue
            if root is None: root=node
            count+=1
            depth+=1
            if count>20000 or depth>18 or len(node.attrib)>40 or max(map(len,node.attrib.values()),default=0)>2048:
                raise ValueError("XML budget exceeded")
            if node.tag=="kf":
                key_count+=1
                if key_count>8192: raise ValueError("Too many keyframes")
            if (not re.fullmatch("[a-zA-Z0-9_-]+",node.tag)
                    or re.search("script|shader|glsl|passes|include|expression",node.tag,re.I)
                    or any(re.search(r"script|shader|glsl|expression|^on[a-z]+|^xmlns",k,re.I)
                           or re.search(r"javascript:|data:|void\s+main\s*\(|#version\s+\d+",v,re.I)
                           for k,v in node.attrib.items())):
                raise ValueError("Active or namespaced XML is not supported")
    parser.close()
    if root.tag!="scene": raise ValueError("Expected scene XML")
    if len(root)>512: raise ValueError("Too many layers")
    for node in root.iter():
        if node.tag=="effect" and re.search("script|shader|glsl|expression",node.get("id",""),re.I):
            raise ValueError("Executable effect")
        for attr in ("startTime","endTime","totalTime","fps"):
            if attr in node.attrib: number(node.attrib[attr])
        if node.tag=="kf": number(node.attrib["t"])
    w,h=map(number,(root.attrib["width"],root.attrib["height"]))
    if min(w,h)<1: raise ValueError("Invalid canvas")
    report=dict(sha256=hashlib.sha256(raw).hexdigest(),canvas=[w,h],time_unit="layer ms assumed",
                direct=[],converted=[],approximate=[],unsupported=[],layers=[],markers=[],
                effect_parameters=[])
    report["declared_totalTime"]=root.get("totalTime")
    report["declared_fps"]=root.get("fps")
    ids=set()
    pending=[]
    fps=plan["fps"]
    def rgb(v):
        if not re.fullmatch("#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?",v): raise ValueError("Invalid color")
        return "#"+v[-6:]
    for layer in root:
        if layer.tag=="bookmark":
            report["markers"].append(round(number(layer.get("t"))*fps/1000))
            continue
        id_=layer.get("id",str(len(ids)))
        if id_ in ids: raise ValueError("Repeated layer id")
        ids.add(id_)
        mode=layer.find("blendMode")
        blend=mode.get("value") if mode is not None else layer.get("blending","normal")
        entry=dict(id=id_,tag=layer.tag,parent=layer.get("parent"),blend=blend,
                   times=[layer.get("startTime"),layer.get("endTime")],
                   effects=[e.get("id") for e in layer.iter("effect")],
                   children=[n.get("id") for n in layer.findall(".//scene/*")],
                   properties=[dict(name=n.get("name") or n.get("id"),keys=len(n.findall("kf")))
                               for n in layer.iter("property")])
        report["layers"].append(entry)
        effect_data=[]
        for node in layer.iter("effect"):
            eid=node.get("id","")
            try:
                effect_data.append((eid,effect_props(node,w,h)))
            except ValueError as exc:
                effect_data.append((eid,{"unreadable":str(exc)}))
        if layer.tag!="text" or blend!="normal" or entry["parent"] is not None:
            for eid,props in effect_data:
                note=dict(layer=id_,effect=eid,properties=props)
                if props.get("unsupported_type") is None and "unreadable" not in props:
                    try:
                        span=max(1,round((number(entry["times"][1])-number(entry["times"][0]))*fps/1000))
                        hint=convert_effect(eid,props,span,fps,w,h)
                    except (ValueError,TypeError):
                        hint=None
                    if hint and hint[0]=="motion":
                        peak=max(abs(v) for keys in hint[1].values() for _,v,*_ in keys)
                        note["suggested_clip_camera"]={
                            "shake":{"amount":round(min(.12,peak*max(w,h)/min(w,h)),4),
                                     "frequency":round(_at(props.get("freq",props.get("speed",3)),.5),3),
                                     "damping":1.2,"rotation":2}}
                        note["loss"]=hint[2]+"; clamped to the engine's 0..0.12 safety cap"
                report["effect_parameters"].append(note)
                report["unsupported"].append([id_,"effect",eid])
            report["unsupported"].append([id_,layer.tag,blend,"layer retained as metadata only"])
            continue
        content=layer.findtext("content","").strip()
        if not 1<=len(content)<=128: raise ValueError("Text length")
        start,end=[round(number(t)*fps/1000) for t in entry["times"]]
        if not 0<=start<end<=plan["frames"]: raise ValueError("Layer outside timeline")
        curves={"opacity":1,"tracking":0,"y":0}
        title=dict(style="Clean Cinematic",preset="cinematic_minimal",text=content,start=start,end=end,
                   font="display",size=min(.26,max(.03,number(layer.get("size","96"))/min(w,h))),
                   mask={"type":"none"},beat_scale_pulse=0,curves=curves,x=.5,y=.5,anchor_center=True,
                   stagger=False,source_layer=id_)
        report["direct"].append([id_,"text"])
        report["approximate"].append([id_,"font, center anchor and text metrics"])
        for node in layer:
            if node.tag=="transform":
                for prop in node:
                    key=prop.tag
                    if key=="location":
                        curves["x"]=curve(prop,0,1/w,-.5)
                        curves["y"]=curve(prop,1,1/h,-.5)
                    elif key in ("opacity","rotation","scale"):
                        curves[key]=curve(prop)
                        if key=="scale" and any("," in v for v in [prop.get("value","")]+[k.get("v","") for k in prop]):
                            if curve(prop,1)!=curves[key]: report["approximate"].append([id_,"uniform scale X only"])
                    else:
                        report["unsupported"].append([id_,key])
                        continue
                    report["converted"].append([id_,key,"normalized, cubic sampled at 25 intervals"])
            elif node.tag=="fillColor":
                v=node.attrib["value"]
                title["fill"]=dict(mode="solid",color=rgb(v),opacity=int(v[1:3],16)/255 if len(v)==9 else 1)
            elif node.tag=="gradient" and node.get("type")=="linear":
                title["fill"]=dict(mode="gradient",colors=[rgb(node.attrib[k]) for k in ("startColor","endColor")])
                report["approximate"].append([id_,"two opaque stops per glyph, default angle"])
            elif node.tag not in ("content","effect","blendMode"):
                report["unsupported"].append([id_,node.tag])
        for key,limits in {"x":(-4,4),"y":(-4,4),"rotation":(-3600,3600),
                           "scale":(.001,8),"opacity":(0,1)}.items():
            if key not in curves: continue
            channel=curves[key]
            values=[row[1] for row in channel] if isinstance(channel,list) else [channel]
            if not all(limits[0]<=v<=limits[1] for v in values):
                raise ValueError(f"Out-of-range transform: {key}")
        for eid,props in effect_data:
            if "unreadable" in props:
                report["unsupported"].append([id_,"effect",eid,props["unreadable"]])
                continue
            try:
                converted=convert_effect(eid,props,end-start,fps,w,h)
            except ValueError as exc:
                report["unsupported"].append([id_,"effect",eid,str(exc)])
                continue
            if converted is None:
                report["effect_parameters"].append(dict(layer=id_,effect=eid,properties=props))
                report["unsupported"].append([id_,"effect",eid])
                continue
            kind,values,loss=converted
            if kind=="motion":
                for axis,keys in values.items():
                    base=curves.get(axis,0)
                    xs,vs=(zip(*[(p[0],p[1]) for p in base]) if isinstance(base,list)
                           else ([-1,2],[float(base),float(base)]))
                    merged=[[round(u,6),round(a+float(np.interp(u,list(xs),list(vs))),6),"linear"]
                            for u,a in zip(np.linspace(0,1,len(next(iter(values.values())))),
                                           (k[1] for k in keys))]
                    curves[axis]=merged
            elif kind=="neon":
                title["neon"]=values
            elif kind=="chromatic":
                title["chromatic"]=values
            elif kind=="blur":
                curves["blur"]=values
            report["converted"].append([id_,"effect",eid,loss])
        pending.append(title)
    plan.setdefault("titles",[]).extend(pending)
    plan.setdefault("imports",[]).append(report)
    return report


def import_scene(file,plan):
    if str(file).startswith(("//","\\\\")) or ".." in Path(file).parts:
        raise ValueError("Use a local project XML")
    p=Path(file).resolve(strict=True)
    if not any(p.is_relative_to(ROOT/b) for b in ("projects","downloads","assets")) or p.suffix.lower()!=".xml":
        raise ValueError("Use a local project XML")
    with p.open("rb") as f: return parse(f.read(1024**2+1),plan)
