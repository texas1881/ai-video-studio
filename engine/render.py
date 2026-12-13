from fractions import Fraction
import json
import math
from pathlib import Path
import re
import subprocess as sp
import tempfile
import time
import cv2 as cv
import numpy as np
from common import BASE, DESIGN, HERE, ROOT, asset, digest, probe, save
import color
import fx
from edit import time_map
from mix import mix
from picture import TemporalMatte, foreground_matte, frames, transition
from typography import (apply_auto_presets, scene_context, title_harmony,
                        title_readability, validate_title)


def validate(plan):
    w,h,fps,n = [plan[k] for k in ("width","height","fps","frames")]
    if (not all(type(x) is int for x in (w,h,fps,n)) or not 1<=fps<=120 or
        not 64<=w<=4096 or not 64<=h<=4096 or w%2 or h%2 or n<1):
        raise ValueError("Expected even 64..4096 frame sizes and integer FPS 1..120")
    clips=plan["clips"]
    for key in ("fade_in_s","fade_out_s"):
        if key in plan and not 0<=plan[key]<=n/fps: raise ValueError("Invalid audio fade")
    if not clips or sum(c["frames"] for c in clips)!=n:
        raise ValueError("Timeline duration mismatch")
    # Resolve scene-driven preset choices before validating each title. Titles that
    # already declare a preset keep it; this never overrides an explicit choice.
    if plan.get("titles"):
        ctx = plan.get("typography_context")
        if ctx is None:
            ctx = scene_context(clips, plan.get("music"))
            ctx["style"] = clips[0].get("style", "Clean Cinematic")
            plan["typography_context"] = ctx
        apply_auto_presets(plan["titles"], ctx)
    for title in plan.get("titles",[]):
        validate_title(title, n)
    color.validate_color(plan)
    fx.validate_fx(plan)
    sources={}
    for item in clips+plan.get("stems",[])+([plan["music"]] if plan.get("music") else []):
        name=item["source"]
        if name not in sources:
            path=asset(name)
            sources[name]=(probe(path),digest(path))
        fingerprint=sources[name][1]
        if item.setdefault("sha256",fingerprint)!=fingerprint:
            raise ValueError(f"Source changed: {name}")
        if item not in clips:
            if not any(s["codec_type"]=="audio" for s in sources[name][0]["streams"]):
                raise ValueError("Missing audio stream")
            if not 0<=item.get("at",0)<n/fps or not 0<=item.get("in",0)<float(sources[name][0]["format"]["duration"]):
                raise ValueError("Audio trim outside media/timeline")
            if not -100<=item.get("db",-6)<=12 or not 0<item.get("length",n/fps)<=86400:
                raise ValueError("Invalid audio gain or length")
    edges=[0]
    for c in clips[1:]:
        kind=c.get("transition","cut")
        if kind not in fx.TRANSITION_KINDS:
            raise ValueError(kind)
        size=0 if kind=="cut" else c["transition_frames"]
        if type(size)!=int or not (0 if kind=="cut" else 1)<=size<=fps*2 or size*w*h*3>384*1024**2:
            raise ValueError("Invalid transition duration")
        edges.append(size)
    edges.append(0)
    timeline=[]
    start=0
    for i,c in enumerate(clips):
        if not 0<=c.get("crop_x",.5)<=1 or not 0<=c.get("crop_y",.5)<=1 or (c.get("grade_backend") or (c.get("color") or {}).get("grade_backend","cpu")) not in ("gl","cpu"):
            raise ValueError("Invalid framing or grade backend")
        info=sources[c["source"]][0]
        v=next(s for s in info["streams"] if s["codec_type"]=="video")
        if v.get("color_transfer") in ("smpte2084","arib-std-b67"):
            raise ValueError("Conform HDR to SDR before grading")
        if not 0<=c["source_in"]<c["source_out"]<=float(v.get("duration",info["format"]["duration"]))+.0001:
            raise ValueError("Trim outside source")
        if c["style"] not in DESIGN["styles"] or c.get("interpolation","nearest") not in ("nearest","blend","flow","rife"):
            raise ValueError("Unknown style or interpolation")
        if not 0<=c.get("shutter",0)<=360 or type(c.get("samples",3))!=int or not 1<=c.get("samples",3)<=8:
            raise ValueError("Invalid motion blur settings")
        if c.get("mask") and (c["mask"] not in ("subject","blur","background",
                "semantic_subject","semantic_background") or
                (c["mask"] in ("subject","blur","background") and not c.get("roi"))):
            raise ValueError("Mask requires a valid mode; ellipse modes need an ROI")
        if c["mask"] in ("semantic_subject","semantic_background") if c.get("mask") else False:
            import semantic
            semantic.class_ids(c.get("classes",["car"]))
            if not .002<=c.get("feather",.02)<=.2 or not 0<c.get("strength",.95)<=1:
                raise ValueError("Semantic feather/strength out of range")
        if not 0<=c.get("feather",.09)<=.5 or type(c.get("reverse",False))!=bool:
            raise ValueError("Invalid feather or reverse flag")
        if c.get("roi") or c.get("mask"):
            x,y,b,d=c["roi"]
            if not (0<=x<x+b<=1 and 0<=y<y+d<=1):
                raise ValueError("ROI must be normalized xywh")
        a,b=edges[i:i+2]
        if type(c["frames"])!=int or c["frames"]<=a-a//2+b//2:
            raise ValueError("Overlapping transitions or empty clip")
        extent=c["frames"]+a//2+b-b//2
        if c.get("reverse") and (c["source_out"]-c["source_in"])*float(Fraction(v["avg_frame_rate"]))*w*h*3>512*1024**2:
            raise ValueError("Split reverse into shorter takes (512 MiB cap)")
        if not 0<=c.get("echo",0)<=.5 or type(c.get("stutter",1))!=int or not 1<=c.get("stutter",1)<=12:
            raise ValueError("Echo/stutter out of range")
        if c.get("roi") and c.get("camera") and any(t.get("occlusion") for t in plan.get("titles",[])):
            raise ValueError("Reframe before tracking for occlusion")
        curve=time_map(extent,c)
        timeline.append((c,start-a//2,curve,a,b,any(s["codec_type"]=="audio" for s in info["streams"]),
                         float(Fraction(v["avg_frame_rate"]))))
        start+=c["frames"]
    return timeline


def compose(plan,segments,stats):
    pending=[]
    for clip,offset,curve,left,right,_,rate in segments:
        track={"source":clip["source"],"offset":offset}
        stats.append(track)
        stream=frames(asset(clip["source"]),clip,plan["width"],plan["height"],rate,curve,track)
        tail=[]
        for i,image in enumerate(stream):
            # Camera impact belongs to the shot itself, so it is baked in before the
            # transition combines this shot with its neighbour.
            if clip.get("camera"):
                image = fx.camera(image, clip["camera"], i, len(curve)-1, plan["fps"])
            cur_roi = track["roi_frames"][i] if i < len(track.get("roi_frames", [])) else None
            if i<left:
                yield transition(pending[i],image,(i+.5)/left,clip["transition"],clip.get("direction",1)), cur_roi, clip
            elif i>=len(curve)-1-right:
                tail.append(image)
            else:
                yield image, cur_roi, clip
        pending=tail


def composite(image, path, occlusion_spec=None, tracked_roi=None, glass_spec=None, matte_state=None):
    rgba=path if isinstance(path,np.ndarray) else cv.imdecode(np.fromfile(path,np.uint8),cv.IMREAD_UNCHANGED)
    if rgba is None or rgba.shape!=(*image.shape[:2],4):
        raise ValueError("Bad title overlay")
    x,y,w,h=cv.boundingRect(rgba[:,:,3])
    if w*h:
        base_frame=image
        image=image.copy()
        region=image[y:y+h,x:x+w]
        if glass_spec and glass_spec.get("enabled"):
            blur_sigma=max(2.0, min(image.shape[:2]) * float(glass_spec.get("backdrop_blur", 0.018)))
            blurred_bg=cv.GaussianBlur(region, (0, 0), blur_sigma)
            text_mask=np.clip(cv.GaussianBlur(rgba[y:y+h,x:x+w,3], (0, 0), blur_sigma*0.6)[:,:,None]/np.float32(255), 0.0, 1.0)
            region[:]= (blurred_bg * np.minimum(1.0, text_mask * 1.35) + region * (1.0 - np.minimum(1.0, text_mask * 1.35))).astype(np.uint8)
        part=rgba[y:y+h,x:x+w]
        bgr=part[:,:,:3]
        alpha=part[:,:,3:]/np.float32(255)
        if occlusion_spec:
            fg=foreground_matte(base_frame, occlusion_spec, tracked_roi)
            if fg is not None:
                if matte_state is not None:
                    fg=matte_state.update(fg)
                if fg is not None:
                    alpha=alpha*(1.0 - fg[y:y+h,x:x+w,None])
        elif matte_state is not None:
            matte_state.update(None)
        region[:]=(bgr*alpha+region*(1-alpha)).astype(np.uint8)
    return image


def overlay_contrast(before,after,alpha):
    """Pixel contrast proxy on opaque overlay cores; combines overlapping title layers."""
    yy,xx=np.nonzero(alpha>=210)
    if len(yy)<16: return None
    def lum(array):
        v=array[yy,xx].astype(np.float32)/255
        v=np.where(v<=.04045,v/12.92,((v+.055)/1.055)**2.4)
        return v@np.array([.0722,.7152,.2126],np.float32)
    a,b=lum(before),lum(after)
    ratio=(np.maximum(a,b)+.05)/(np.minimum(a,b)+.05)
    return dict(pixels=len(yy),p10=round(float(np.percentile(ratio,10)),2),
                median=round(float(np.median(ratio)),2))


def typography_qa(plan):
    """Objective typography checks: readability contrast, color harmony, curve smoothness.

    These are geometric and colorimetric proxies computed from the plan itself.
    They flag risky titles for human review; they are not a perceptual verdict and
    never replace looking at the rendered frames.
    """
    titles = plan.get("titles") or []
    if not titles:
        return []
    ctx = plan.get("typography_context") or {}
    clips = plan.get("clips") or []
    report = []
    for i, raw in enumerate(titles):
        try:
            t = validate_title(raw, plan["frames"])
        except ValueError as exc:
            report.append({"index": i, "ok": False, "notes": [f"invalid: {exc}"]})
            continue
        # Use the shot under the title, rather than assuming every title opens the edit.
        midpoint=(t["start"]+t["end"]-1)//2
        luma=None
        for clip in clips:
            midpoint-=clip.get("frames",plan["frames"])
            if midpoint<0:
                luma=clip.get("light")
                break
        read = title_readability(t, scene_style=t.get("style"), scene_luma=luma)
        harm = title_harmony(t, scene_style=t.get("style"))
        notes = list(read["notes"])
        if harm["family"] == "deliberate_contrast" and read["effective_contrast"] < 4.5:
            notes.append("deliberate color contrast with low effective contrast: verify on scene")
        # Notes split by severity: `ok` fails only on an objective problem
        # (contrast under the WCAG large-text floor, a real curve discontinuity)
        # or on an explicit request to check the title against scene pixels.
        # Purely informational notes (a translucent fill, a fast-but-continuous
        # segment) stay in the record without blocking approval.
        verify = [n for n in notes if "verify" in n or "confirm" in n]
        report.append({
            "index": i,
            "text": t.get("text", "")[:40],
            "preset": t.get("preset"),
            "preset_reason": t.get("preset_reason"),
            "readability": read,
            "harmony": harm,
            "ok": read["ok"] and not verify,
            "verify": verify,
            "notes": notes,
        })
    return report


def active_title_specs(titles, frame_idx):
    occlusion = None
    glass = None
    for raw in titles:
        if raw["start"] <= frame_idx < raw["end"]:
            t = validate_title(raw, max(frame_idx + 1, raw["end"]))
            if t.get("occlusion"):
                occlusion = t["occlusion"]
            if t.get("glass") and t["glass"].get("enabled"):
                glass = t["glass"]
    return occlusion, glass


def encoder(plan):
    if plan.get("preview"):
        test=sp.run([*BASE,"-f","lavfi","-i",f"color=s={plan['width']}x{plan['height']}",
                     "-frames:v","2","-c:v","h264_nvenc","-f","null","-"],capture_output=True)
        if not test.returncode:
            return ["h264_nvenc","-preset","p3","-rc","vbr","-cq","20","-b:v","0"]
        return ["libx264","-preset","veryfast","-crf","20"]
    return ["libx264","-crf","16","-preset","medium"]


def encode(plan,timeline,work,stats):
    import prism
    import lens
    from picture import reset_mattes
    lens.reset()
    reset_mattes()
    gpu,cpu=prism.apply.frames,prism.apply.fallbacks
    w,h,fps=plan["width"],plan["height"],plan["fps"]
    wav=mix(plan,timeline,work)
    titles=work/"titles"
    if plan.get("titles"):
        # Only motion metadata is passed into the local renderer.
        gfx = {k:plan[k] for k in ("titles","frames","fps","width","height")}
        if "beat_frames" in plan:
            gfx["beat_frames"] = plan["beat_frames"]
        save(work/"graphics.json", gfx)
        sp.run(["node",HERE/"overlay.mjs",work/"graphics.json",titles],cwd=HERE,check=True)
    out=work/"master.mp4"
    args=[*BASE,"-f","rawvideo","-pixel_format","bgr24","-video_size",f"{w}x{h}","-framerate",str(fps),"-i","-"]
    if wav:
        args+=["-i",wav,"-c:a","aac","-b:a","256k"]
    if plan.get("credits"):
        args+=["-metadata","comment="+plan["credits"]]
    codec=encoder(plan)
    # FFmpeg 9 may propagate unknown primaries from raw BGR despite codec options.
    args+=["-vf","scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
           "setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709",
           "-c:v",*codec,"-bsf:v","h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1",
           "-movflags","+faststart+write_colr",out]
    plan_titles = plan.get("titles", [])
    matte_state = TemporalMatte() if any(t.get("occlusion") for t in plan_titles) else None
    unsafe=set()
    contrast_samples=[]
    with sp.Popen(args,stdin=sp.PIPE) as enc:
        for i,(im,cur_roi,clip) in enumerate(compose(plan,timeline,stats)):
            # Global order: colour first (so grain and type are not graded twice),
            # then beat impulses, then the film-look stack, then typography on top.
            if plan.get("color"):
                im = color.apply_uint8(im, plan["color"])
            im = fx.impacts(im, plan, i, plan["fps"])
            im = fx.overlay(im, plan, i, plan["fps"])
            overlay=titles/f"{i}.png"
            if overlay.exists():
                occ_spec, glass_spec = active_title_specs(plan_titles, i)
                rgba=cv.imdecode(np.fromfile(overlay,np.uint8),cv.IMREAD_UNCHANGED)
                if rgba is None or rgba.shape!=(h,w,4): raise ValueError("Bad title overlay")
                alpha=rgba[:,:,3]
                if h>w:
                    x,y,b,d=cv.boundingRect((alpha>72).astype(np.uint8))
                    if b and (x<.1*w or y<.1*h or x+b>w*.89 or y+d>h*.8):
                        unsafe.add(i)
                before=im
                im=composite(im,rgba,occ_spec,cur_roi or clip.get("roi"),glass_spec,matte_state)
                if i%max(1,fps//5)==0:
                    sample=overlay_contrast(before,im,alpha)
                    if sample: contrast_samples.append(dict(frame=i,**sample))
            elif matte_state:
                matte_state.update(None)
            enc.stdin.write(np.ascontiguousarray(im).tobytes())
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError("Encoder failed")
    if matte_state is not None:
        stats.append(matte_state.stats())
    from picture import _MATTE_STATES
    for state in _MATTE_STATES.values():
        stats.append(state.stats())
    for s in stats:
        s.pop("roi_frames", None)
    return out,bool(wav),{"encoder":codec,"gl":lens.metrics,"unsafe_title_frames":sorted(unsafe),
        "overlay_core_contrast":contrast_samples,
        "prism":{"gpu":prism.backend().name if prism.apply.frames>gpu else None,
                 "gpu_frames":prism.apply.frames-gpu,"cpu_frames":prism.apply.fallbacks-cpu}}


def flash_review(luma_means, fps):
    """Numeric flicker screen over mean frame luminance.

    A flash cycle is counted when the frame mean crosses the whole-clip mean by
    more than 10% in a single frame. Counting mean crossings (rather than every
    luminance step) keeps ordinary hard cuts, which usually stay on one side of
    the mean, from being mistaken for flicker.

    Returns the largest number of flash cycles inside any one-second window.
    This is an advisory screen, not a certified Harding pass, and it only ever
    adds a review flag - it never fails a render on its own.
    """
    if not luma_means or len(luma_means) < 3:
        return 0
    arr = np.asarray(luma_means, np.float32)
    reference = float(arr.mean())
    if reference <= 1:
        return 0
    rel = arr / reference
    delta = np.diff(rel)
    above = rel > 1.0
    crossing = (~above[:-1]) & above[1:] & (np.abs(delta) > 0.10)
    events = np.flatnonzero(crossing)
    if events.size == 0:
        return 0
    window = max(1, int(fps))
    worst, left = 0, 0
    for right, at in enumerate(events):
        while events[left] <= at - window:
            left += 1
        worst = max(worst, right - left + 1)
    return worst


def picture_checks(out,plan):
    cap=cv.VideoCapture(str(out))
    samples,duplicates,black=[],[],[]
    previous=None
    try:
        while True:
            ok,image=cap.read()
            if not ok: break
            small=cv.resize(image,(96,160),interpolation=cv.INTER_AREA)
            l=cv.cvtColor(small,cv.COLOR_BGR2GRAY)
            if previous is not None and np.array_equal(previous,small): duplicates.append(len(samples))
            if l.max()<5: black.append(len(samples))
            samples.append((l.mean(),(l<=2).mean(),(small.max(axis=2)>=253).mean()))
            previous=small
    finally:
        cap.release()
    if len(samples)!=plan["frames"]: raise ValueError("Incomplete picture check")
    m,sh,hi=np.asarray(samples).T
    return dict(duplicates=duplicates,black=black,shadow_fraction_mean=float(sh.mean()),
                clipped_channel_fraction_max=float(hi.max()),luma_range=[float(m.min()),float(m.max())]),m.tolist()


def qa(out,plan,sound,luma_means=None):
    info=probe(out,True)
    v=next(s for s in info["streams"] if s["codec_type"]=="video")
    if (v["codec_name"]!="h264" or v["pix_fmt"]!="yuv420p" or int(v["nb_read_frames"])!=plan["frames"]
        or (v["width"],v["height"])!=(plan["width"],plan["height"]) or Fraction(v["avg_frame_rate"])!=plan["fps"]):
        raise ValueError(info)
    if v.get("color_range")!="tv" or any(v.get(k)!="bt709" for k in ("color_primaries","color_space","color_transfer")):
        raise ValueError("Expected limited-range Rec.709 in decoded bitstream")
    for stream in info["streams"]:
        if abs(float(stream["duration"])-plan["frames"]/plan["fps"])>max(1/plan["fps"],.025):
            raise ValueError("Duration mismatch")
    args=[*BASE,"-v","info","-i",out,"-map","0:v:0","-vf","blackdetect=d=0.3:pix_th=0.025,freezedetect=d=1.5"]
    if sound:
        a=next(s for s in info["streams"] if s["codec_type"]=="audio")
        if (a["codec_name"],a["channels"],a["sample_rate"])!=("aac",2,"48000"):
            raise ValueError(a)
        args+=["-map","0:a:0","-af","silencedetect=n=-55dB:d=0.35,ebur128=peak=true:framelog=verbose"]
    log=sp.run([*args,"-f","null","-"],check=True,capture_output=True).stderr.decode(errors="replace")
    info["review"]=[s for s in log.splitlines() if any(k in s for k in ("black_start:","freeze_","silence_start:"))]
    if sound:
        lufs=float(re.findall(r"I:\s+([-\d.inf]+) LUFS",log)[-1])
        peak=float(re.findall(r"Peak:\s+([-\d.inf]+) dBFS",log)[-1])
        if not math.isfinite(lufs+peak):
            raise ValueError("Silent audio")
        info.update(lufs=lufs,true_peak=peak)
        if peak> -1.5 or abs(lufs-plan.get("lufs",-14))>1:
            info["review"].append("Audio outside target")
    checks,luma_means=picture_checks(out,plan)
    info["picture"]=checks
    beat_frames=plan.get("beat_frames") or []
    info["cut_beat_offsets"]=[dict(frame=int(f),offset_frames=int(f-min(beat_frames,key=lambda b:abs(b-f))))
                              for f in np.cumsum([c["frames"] for c in plan["clips"]])[:-1] if beat_frames]
    info["sfx_sync"]=[]
    for stem in plan.get("stems",[]):
        if "sync_frame" not in stem or "sync_s" not in stem: continue
        scheduled=round(stem.get("at",0)*48000)+round(stem["sync_s"]*48000)-round(stem.get("in",0)*48000)
        error=scheduled-round(stem["sync_frame"]*48000/plan["fps"])
        info["sfx_sync"].append(dict(frame=stem["sync_frame"],schedule_error_samples=error))
        if abs(error)>48000/plan["fps"]: info["review"].append("Inspect SFX schedule")
    for key in ("duplicates","black"):
        if checks[key]: info["review"].append(f"Inspect {key} frames")
    if checks["clipped_channel_fraction_max"]>.03: info["review"].append("Check clipped highlights")
    swings = flash_review(luma_means, plan["fps"])
    if swings>3:
        info["review"].append(f"Photosensitivity screen: {swings} luminance swings in one second")
    info["flash_screen"] = {"swings_per_second_max": swings, "threshold": 0.10,
                            "certified_harding_pass": False}
    info.update(sha256=digest(out),decoded=True)
    info["typography"] = typography_qa(plan)
    # Keep the two severities apart: an objective failure (contrast under the
    # floor, a real curve pop) is a defect, while a "verify" note only asks a
    # human to look at those titles against real scene pixels.
    if any(not t.get("ok", True) for t in info["typography"]):
        if any(not t["readability"]["ok"] for t in info["typography"]):
            info["review"].append("Review typography readability")
        pending = [t for t in info["typography"] if not t.get("ok", True)]
        if pending:
            names = ", ".join(sorted({t.get("preset") or "?" for t in pending}))
            info["review"].append(f"Verify typography on scene: {names}")
    return info


def render(plan,job):
    start=time.perf_counter()
    timeline=validate(plan)
    plan.setdefault("titles",[])
    version_dir=ROOT/"projects"/job
    version_dir.mkdir(parents=True,exist_ok=True)
    rev=1
    while True:
        name=f"{job}_v{rev:03}"
        dest=ROOT/"renders"/(name+".mp4")
        preview=ROOT/"previews"/name
        snapshot=version_dir/f"v{rev:03}"
        if not (dest.exists() or preview.exists() or snapshot.exists()):
            snapshot.mkdir()
            preview.mkdir()
            break
        rev+=1
    save(snapshot/"edit.json",plan)
    save(snapshot/"design.json",DESIGN)
    save(snapshot/"build.json",{p.name:digest(p) for p in HERE.iterdir()
         if p.is_file() and p.suffix in (".py",".json",".jsx",".mjs",".cl",".lock")})
    stats=[]
    with tempfile.TemporaryDirectory(dir=ROOT/"cache") as temp:
        out,sound,metrics=encode(plan,timeline,Path(temp),stats)
        result=qa(out,plan,sound)
        result.update(metrics,elapsed_s=round(time.perf_counter()-start,2))
        if metrics["unsafe_title_frames"]: result["review"].append("Check mobile safe area")
        if any(s["median"]<3 for s in metrics["overlay_core_contrast"]):
            result["review"].append("Inspect low overlay/scene contrast")
        result["tracking"]=stats
        if any(t.get("flow_fallbacks") for t in stats):
            result["review"].append("Inspect optical flow fallbacks")
        if any(t.get("lost") for t in stats if "lost" in t):
            result["review"].append("Review low-confidence tracking")
        for entry in stats:
            conf = entry.get("matte_confidence")
            if conf is not None and (conf < 0.5 or entry.get("matte_low_confidence_frames", 0) > 0):
                result["review"].append("Review occlusion matte stability")
            sem = entry.get("semantic_confidence")
            if sem is not None and (sem < 0.5 or entry.get("semantic_low_confidence_frames", 0) > 0):
                result["review"].append("Review semantic matte stability")
        if dest.exists():
            raise FileExistsError(dest)
        out.rename(dest)
    save(snapshot/"qa.json",result)
    stride=max(1,plan["frames"]//12)
    sp.run([*BASE,"-i",dest,"-vf",f"select='not(mod(n,{stride}))',scale=320:-2,tile=3x4:nb_frames={min(12,plan['frames'])}",
            "-frames:v","1",preview/"sheet.jpg"],check=True)
    print(dest,preview,snapshot,result["review"])
