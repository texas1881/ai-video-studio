import math
import subprocess as sp
from functools import lru_cache
from pathlib import Path
from common import BASE, DESIGN, ROOT
import color
import fx
import cv2 as cv
import numpy as np


def grade(frame, clip):
    style=DESIGN["styles"][clip["style"]]
    def rgb(name):
        return np.array(list(bytes.fromhex(DESIGN["palette"][style[name]][1:]))[::-1],np.float32)/255
    # Keep specular highlights and true blacks neutral. Use shot statistics, not per-frame auto exposure.
    amt=np.clip(clip.get("grade",1),0,1.5)
    if not amt:
        return frame
    light=clip.get("light",.45)
    energy=clip.get("energy",.5)
    gain=amt*(.72+.28*energy)*min(1,1.4-light)
    img=frame.astype(np.float32)/255
    lum=cv.cvtColor(img,cv.COLOR_BGR2GRAY)[:,:,None]
    img+=(img-lum)*((style["saturation"]-1)*gain)
    img+=(lum-.42)*((style["contrast"]-1)*gain)*4*lum*(1-lum)
    for key,weight in [("shadow",1-lum),("light",lum)]:
        c=rgb(key)
        img+=gain*style["tint"]*(c-c.mean())*weight*lum*(1-lum)*4
    return np.clip(img*255+.5,0,255).astype(np.uint8)


class Tracker:
    """Normalized ROI, forward/backward Lucas-Kanade with outlier rejection."""
    def __init__(self, roi):
        self.box=np.array(roi,dtype=float)
        self.prev=None
        self.lost=0
        self.updates=0

    def update(self, frame):
        gray=cv.cvtColor(frame,cv.COLOR_BGR2GRAY)
        # Stabilize LK patch scale and corner spacing across 540p, 1080p and UHD.
        if max(gray.shape)>960:
            scale=960/max(gray.shape)
            gray=cv.resize(gray,None,fx=scale,fy=scale,interpolation=cv.INTER_AREA)
        h,w=gray.shape
        x,y,b,d=np.rint(self.box*[w,h,w,h]).astype(int)
        if self.prev is not None:
            mask=np.zeros_like(gray)
            mask[y:y+d,x:x+b]=255
            pts=cv.goodFeaturesToTrack(self.prev,90,.012,5,mask=mask)
            shift=None
            if pts is not None and len(pts)>=4:
                new,ok,_=cv.calcOpticalFlowPyrLK(self.prev,gray,pts,None)
                back,ok2,_=cv.calcOpticalFlowPyrLK(gray,self.prev,new,None)
                good=(ok[:,0]*ok2[:,0]>0)&(np.linalg.norm((back-pts)[:,0],axis=1)<1.5)
                if good.sum()>=4:
                    delta=(new-pts)[good,0]
                    mid=np.median(delta,axis=0)
                    if np.mean(np.linalg.norm(delta-mid,axis=1)<4)>.5:
                        shift=mid
            if shift is None:
                self.lost+=1
            else:
                self.box[:2]=np.clip(self.box[:2]+shift/[w,h],0,1-self.box[2:])
                self.updates+=1
        self.prev=gray
        return self.box.copy()


def masked(frame, clip, roi):
    mode=clip.get("mask")
    look=grade(frame,clip) if mode!="blur" else frame
    if clip.get("color"):
        backend=clip.get("grade_backend") or clip["color"].get("grade_backend","cpu")
        if backend=="gl" and not clip["color"].get("skin_protection"):
            import lens
            look=lens.apply(look,grade=clip["color"])
        else:
            look = color.apply_uint8(look, clip["color"])
    if mode in ("semantic_subject","semantic_background"):
        import semantic
        h,w=frame.shape[:2]
        state=clip.get("_semantic_state")
        if state is None:
            state=clip["_semantic_state"]=semantic.SemanticMatte(
                clip.get("classes",["car"]),clip.get("feather",.02),clip.get("strength",.95))
        alpha=state.update(frame)
        if mode=="semantic_background":
            alpha=1-alpha
        look=np.rint(look*alpha[...,None]+frame*(1-alpha[...,None])).astype(np.uint8)
    elif roi is not None and mode:
        h,w=frame.shape[:2]
        x,y,b,d=roi*[w,h,w,h]
        alpha=np.zeros((h,w),np.uint8)
        cv.ellipse(alpha,(round(x+b/2),round(y+d/2)),(round(b/2),round(d/2)),0,0,360,255,-1)
        alpha=cv.GaussianBlur(alpha,(0,0),max(.5,min(b,d)*clip.get("feather",.09)))[:,:,None]/np.float32(255)
        if mode=="background":
            alpha=1-alpha
        elif mode=="blur":
            look=cv.GaussianBlur(frame,(0,0),min(h,w)*.025)
        elif mode!="subject":
            raise ValueError("Unknown mask mode")
        look=np.rint(look*alpha+frame*(1-alpha)).astype(np.uint8)
    return look


# Persistent semantic matte states, keyed by configuration. Reset per render.
_MATTE_STATES = {}


def reset_mattes():
    _MATTE_STATES.clear()


class TemporalMatte:
    """Exponentially-smoothed occlusion matte with a flicker confidence metric.

    This is NOT semantic segmentation or depth estimation. It stabilises the
    luma/saliency/ROI heuristic above across frames so the text-behind-subject
    mask does not flicker. `confidence` drops when the raw matte moves a lot
    between frames; low confidence means the mask is guessing and the result
    needs human review rather than trust.
    """

    def __init__(self, decay=0.65):
        self.decay = float(decay)
        self.prev = None
        self.confidence = 1.0
        self.updates = 0
        self.low_confidence_frames = 0
        self.active_confidences = []

    def update(self, raw):
        if raw is None:
            # No occlusion active this frame; do not let idle frames reset the
            # reported confidence of the frames where a matte was actually built.
            self.prev = None
            return None
        if self.prev is None or self.prev.shape != raw.shape:
            smoothed = raw
            delta = 0.0
        else:
            delta = float(np.abs(raw - self.prev).mean())
            smoothed = self.decay * self.prev + (1.0 - self.decay) * raw
        # Mean absolute frame-to-frame change above ~0.10 means the heuristic
        # is chasing noise instead of a stable subject.
        self.confidence = float(np.clip(1.0 - delta * 6.0, 0.0, 1.0))
        self.active_confidences.append(self.confidence)
        if self.confidence < 0.5:
            self.low_confidence_frames += 1
        self.prev = smoothed
        self.updates += 1
        return smoothed

    def stats(self):
        active = self.active_confidences
        return {
            "matte_updates": self.updates,
            "matte_confidence": round(float(np.mean(active)), 3) if active else None,
            "matte_min_confidence": round(float(np.min(active)), 3) if active else None,
            "matte_low_confidence_frames": self.low_confidence_frames,
            "matte_is_depth_estimation": False,
        }


def foreground_matte(frame, spec, tracked_roi=None):
    """Build a normalized [0..1] foreground occlusion matte placing subject pixels in front of typography.
    Modes:
      - auto_luma_depth: combines edge saliency, local contrast, and center-weighted subject prior
      - roi_foreground: uses tracked ROI or spec['roi'] with grabcut/contrast refinement
      - ellipse_subject: smooth feathered ellipse around tracked ROI or spec['roi']
      - combined_subject: merges ellipse ROI prior with local gradient/luma saliency
    """
    if not spec:
        return None
    cfg = {"mode": spec} if isinstance(spec, str) else dict(spec)
    mode = cfg.get("mode", "auto_luma_depth")
    if mode == "none":
        return None
    if mode == "semantic_subject":
        # Real class segmentation (tools/deeplab), not a luma/ROI guess. The state
        # is cached per configuration so EMA smoothing survives across frames.
        import semantic
        key = ("semantic_subject", tuple(cfg.get("classes", ["car"])),
               round(float(cfg.get("feather", .02)), 4), round(float(cfg.get("strength", .95)), 3),
               round(float(cfg.get("decay", .72)), 3))
        state = _MATTE_STATES.get(key)
        if state is None:
            state = _MATTE_STATES[key] = semantic.SemanticMatte(
                cfg.get("classes", ["car"]), cfg.get("feather", .02),
                cfg.get("strength", .95), cfg.get("decay", .72))
        return state.update(frame)
    h, w = frame.shape[:2]
    roi = tracked_roi if tracked_roi is not None else cfg.get("roi", [0.28, 0.16, 0.44, 0.72])
    rx, ry, rw, rh = [float(v) for v in roi]
    feather = max(1.5, min(w, h) * float(cfg.get("feather", 0.045)))

    ellipse = np.zeros((h, w), np.float32)
    cv.ellipse(
        ellipse,
        (round((rx + rw * 0.5) * w), round((ry + rh * 0.5) * h)),
        (max(2, round(rw * 0.5 * w)), max(2, round(rh * 0.5 * h))),
        0, 0, 360, 1.0, -1
    )
    ellipse = cv.GaussianBlur(ellipse, (0, 0), feather)

    if mode == "ellipse_subject":
        return np.clip(ellipse * float(cfg.get("strength", 0.92)), 0.0, 1.0)

    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    gx = cv.Sobel(gray, cv.CV_32F, 1, 0, ksize=3)
    gy = cv.Sobel(gray, cv.CV_32F, 0, 1, ksize=3)
    grad = np.hypot(gx, gy)
    grad = cv.GaussianBlur(grad, (0, 0), max(1.5, min(w, h) * 0.012))
    p92 = float(np.percentile(grad, 92))
    saliency = np.clip(grad / max(p92, 1e-4), 0.0, 1.0)

    luma_thresh = float(cfg.get("luma_threshold", 0.36))
    invert = bool(cfg.get("invert_luma", False))
    luma_mask = (1.0 - gray if invert else gray)
    luma_gate = np.clip((luma_mask - luma_thresh) / max(0.08, 1.0 - luma_thresh), 0.0, 1.0)

    if mode == "roi_foreground":
        box_mask = np.zeros((h, w), np.float32)
        x0, y0 = max(0, round(rx * w)), max(0, round(ry * h))
        x1, y1 = min(w, round((rx + rw) * w)), min(h, round((ry + rh) * h))
        box_mask[y0:y1, x0:x1] = 1.0
        box_mask = cv.GaussianBlur(box_mask, (0, 0), feather)
        matte = box_mask * np.clip(0.55 * saliency + 0.65 * luma_gate, 0.0, 1.0)
    elif mode == "combined_subject":
        matte = ellipse * np.clip(0.5 * saliency + 0.65 * luma_gate + 0.25, 0.0, 1.0)
    elif mode == "auto_luma_depth":
        matte = ellipse * np.clip(0.6 * saliency + 0.55 * luma_gate, 0.0, 1.0)
    else:
        raise ValueError(f"Unknown occlusion mode: {mode}")

    matte = cv.GaussianBlur(matte, (0, 0), max(1.0, feather * 0.45))
    return np.clip(matte * float(cfg.get("strength", 0.95)), 0.0, 1.0)


def tween(a,b,k,mode,flow_cache):
    if mode=="nearest" or k<.001:
        return a if k<.5 else b
    if mode=="blend":
        return cv.addWeighted(a,1-k,b,k,0)
    if mode!="flow":
        raise ValueError("Expected nearest, blend or flow")
    h,w=a.shape[:2]
    if not flow_cache:
        scale=min(1,720/max(w,h))
        def gray(im):
            return cv.resize(cv.cvtColor(im,cv.COLOR_BGR2GRAY),None,fx=scale,fy=scale)
        left,right=gray(a),gray(b)
        # Never synthesize an intermediate over a large luminance discontinuity.
        delta=cv.absdiff(left,right)
        if delta.mean()>44 or (delta.mean()>9 and cv.matchTemplate(left,right,cv.TM_CCOEFF_NORMED)[0,0]<.16):
            return a if k<.5 else b
        fields=[cv.calcOpticalFlowFarneback(u,v,None,.5,4,19,4,7,1.5,0)
                for u,v in ((left,right),(right,left))]
        forward,reverse=fields
        xy=grid(left.shape[1],left.shape[0])
        err=forward+cv.remap(reverse,xy+forward,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
        moving=np.sum(forward**2,axis=2)>1
        if moving.any() and np.mean(np.sum(err[moving]**2,axis=1)>4)>.36:
            return a if k<.5 else b
        flow_cache.extend(cv.resize(flow,(w,h))/scale for flow in fields)
    xy=grid(w,h)
    def warp(im,field,f):
        return cv.remap(im,xy-field*f,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
    return cv.addWeighted(warp(a,flow_cache[0],k),1-k,warp(b,flow_cache[1],1-k),k,0)


@lru_cache(maxsize=2)
def grid(w,h):
    return np.stack(np.meshgrid(np.arange(w,dtype=np.float32),np.arange(h,dtype=np.float32)),axis=-1)


def frames(path,clip,w,h,source_fps,curve,stats):
    duration=clip["source_out"]-clip["source_in"]
    count=max(1,round(duration*source_fps))
    crop_x=clip.get("crop_x",.5)
    filters=(f"fps={source_fps},scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,"
             f"crop={w}:{h}:(iw-ow)*{crop_x}:(ih-oh)*{clip.get('crop_y',.5)},setsar=1")
    if clip.get("reverse"):
        filters+=f",trim=end_frame={count},reverse,setpts=PTS-STARTPTS"
    tracker=Tracker(clip["roi"]) if clip.get("roi") else None
    shutter=clip.get("shutter",0)/360
    samples=int(clip.get("samples",3)) if shutter else 1
    cache={}
    flow=[]
    pair=-1
    decoded=-1
    stats.update(lost=0,updates=0,held_source_frames=[],roi_frames=[])
    proc=None
    rife_tmp=None
    files=None
    sampling=clip.get("interpolation","nearest")
    try:
        if sampling=="rife":
            # Offline batch interpolation: one RIFE process per source range and
            # never across a cut. Sampling is then nearest on real + synthesised
            # frames; rife_factor sets how many intermediate frames are made.
            import rife as rife_backend, tempfile, shutil
            if not rife_backend.available():
                raise ValueError("interpolation 'rife' needs tools/rife; use blend or flow instead")
            rife_tmp=Path(tempfile.mkdtemp(dir=ROOT/"cache"))
            src=rife_tmp/"src"; src.mkdir()
            sp.run([*BASE,"-protocol_whitelist","file","-ss",str(clip["source_in"]),"-i",path,
                    "-map","0:v:0","-an","-vf",filters,"-frames:v",str(count),str(src/"%08d.png")],check=True)
            factor=int(clip.get("rife_factor",2))
            if not 2<=factor<=8: raise ValueError("rife_factor must stay in 2..8")
            stats["rife"]=rife_backend.run(src,rife_tmp/"out",count*factor)
            files=sorted((rife_tmp/"out").rglob("*.png"))
            count=len(files)
            sampling="nearest"
        else:
            cmd=[*BASE,"-protocol_whitelist","file","-ss",str(clip["source_in"]),"-i",path,
                 "-map","0:v:0","-an","-vf",filters,"-frames:v",str(count),"-pix_fmt","bgr24","-f","rawvideo","-"]
            proc=sp.Popen(cmd,stdout=sp.PIPE)
        def pull():
            nonlocal decoded
            if proc is not None:
                data=proc.stdout.read(w*h*3)
                if len(data)!=w*h*3:
                    raise ValueError(f"Insufficient source frames at {decoded+1} / {count}")
                image=np.frombuffer(data,np.uint8).reshape(h,w,3)
            else:
                image=cv.imread(str(files[decoded+1]),cv.IMREAD_COLOR)
                if image is None:
                    raise ValueError(f"Missing interpolated frame at {decoded+1} / {count}")
            decoded+=1
            box=None
            if tracker:
                losses=tracker.lost
                box=tracker.update(image)
                if tracker.lost!=losses:
                    stats["held_source_frames"].append(decoded)
            cache[decoded]=(image,box)
            cache.pop(decoded-2,None)
        previous=None
        for i,(lo,hi) in enumerate(zip(curve,curve[1:])):
            center=(lo+hi)/2
            span=(hi-lo)*shutter
            times=center+span*((np.arange(samples)+.5)/samples-.5)
            acc=None
            for t in times:
                q=float(np.clip(t*count-.5,0,count-1))
                j=int(q)
                last=min(count-1,j+1)
                while decoded<last:
                    pull()
                if pair!=j:
                    flow.clear()
                    pair=j
                im=tween(cache[j][0],cache[last][0],q-j,sampling,flow)
                if sampling=="flow" and q-j>.001 and not flow:
                    stats["flow_fallbacks"]=stats.get("flow_fallbacks",0)+1
                if samples>1:
                    if acc is None:
                        acc=im.astype(np.float32)
                    else:
                        acc+=im
            if samples>1:
                im=cv.convertScaleAbs(acc,alpha=1/samples)
            cur_roi = cache[j][1]
            stats["roi_frames"].append(cur_roi.tolist() if cur_roi is not None else None)
            look=masked(im,clip,cur_roi)
            if clip.get("echo") and previous is not None:
                look=fx.mix(look,previous,clip["echo"])
            if previous is None or i%clip.get("stutter",1)==0:
                previous=look
            yield previous
        if proc is not None:
            while proc.stdout.read(1024*1024):
                pass
            if proc.wait():
                raise RuntimeError("Source decode failed")
        if tracker:
            stats.update(lost=tracker.lost,updates=tracker.updates,final_roi=tracker.box.tolist())
    finally:
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
            proc.stdout.close()
            proc.wait()
        if rife_tmp is not None:
            shutil.rmtree(rife_tmp,ignore_errors=True)


def transition(a,b,progress,kind,direction=1):
    # fx.py owns the nine newer kinds; the six original ones keep their exact
    # behaviour here so previously rendered plans stay reproducible.
    if kind not in fx.LEGACY_KINDS:
        return fx.transition(a,b,progress,kind,direction)
    k=.5-.5*math.cos(math.pi*progress)
    if kind=="dissolve":
        return cv.addWeighted(a,1-k,b,k,0)
    h,w=a.shape[:2]
    axis=1 if kind in ("left","right") else 0
    dim=(h,w)[axis]
    positive=kind in ("down","right")
    offset=round(dim*(1-k if positive else k))
    strip=np.concatenate((b,a) if positive else (a,b),axis=axis)
    image=strip[:,offset:offset+w] if axis else strip[offset:offset+h]
    radius=round(math.sin(math.pi*k)*dim*.012)
    return cv.blur(image,(radius*2+1,1) if axis else (1,radius*2+1))
