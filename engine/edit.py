"""Shot selection and rhythm decisions are proposals, not irreversible media edits."""
import numpy as np


def bezier(x, controls):
    """Invert cubic x(t) before evaluating y(t); supports vectors and scalars."""
    a,b,c,d=controls
    if not (0<=a<=1 and 0<=c<=1 and -4<=b<=4 and -4<=d<=4):
        raise ValueError("Invalid Bezier controls")
    def f(t,m,n):
        return 3*(1-t)**2*t*m+3*(1-t)*t*t*n+t**3
    lo,hi=np.zeros_like(x,dtype=float),np.ones_like(x,dtype=float)
    for _ in range(23):
        mid=(lo+hi)/2
        left=f(mid,a,c)<x
        lo,hi=np.where(left,mid,lo),np.where(left,hi,mid)
    return np.where(x<=0,0,np.where(x>=1,1,f((lo+hi)/2,b,d)))


def time_map(n,clip):
    """Increasing source clock. Reverse is implemented at the decoder and mixer."""
    if type(n)!=int or n<1: raise ValueError("Expected a positive frame count")
    if "speed_bezier" in clip:
        keys=clip["speed_bezier"]
        speed_map(1,[row[:2] for row in keys])
        t=(np.arange(n*8)+.5)/(n*8)
        v=np.zeros_like(t)
        for (a,r,control),next_key in zip(keys,keys[1:]):
            b,s=next_key[:2]
            sel=(t>=a)&(t<b)
            v[sel]=r+(s-r)*bezier((t[sel]-a)/(b-a),control)
        if not np.isfinite(v).all() or min(v)<=0:
            raise ValueError("Speed curve crosses zero")
        clock=np.r_[0,v.reshape(n,8).sum(axis=1).cumsum()]
        clock/=clock[-1]
    else:
        clock=speed_map(n,clip.get("speed",[[0,1],[1,1]]))
    if "freeze" in clip:
        start,end=clip["freeze"]
        if type(start)!=int or type(end)!=int or not 0<=start<end<n: raise ValueError("Freeze range")
        clock[end:]=np.interp(np.linspace(start,n,n-end+1),np.arange(start,n+1),clock[start:])
        clock[start:end]=clock[start]
    return clock


def speed_map(frames, keys):
    """Integral of piecewise cubic smoothstep; speeds are relative to shot average."""
    k = np.asarray(keys, dtype=float)
    if (k.ndim != 2 or k.shape[1]!=2 or len(k)<2 or not np.isfinite(k).all()
            or k[0,0]!=0 or k[-1,0]!=1 or np.any(np.diff(k[:,0])<=0) or np.any(k[:,1]<=0)):
        raise ValueError("speed: increasing [time, positive speed] keys from 0 to 1 required")
    t = np.linspace(0,1,frames+1)
    integral = np.zeros_like(t)
    for (a,v),(b,w) in zip(k,k[1:]):
        x = np.clip((t-a)/(b-a),0,1)
        integral += (b-a)*(v*x + (w-v)*(x**3-.5*x**4))
    return integral/integral[-1]


def choose_style(shot, music):
    if shot["luma"] < .36 and (music["bpm"]>=105 or shot["motion"]>2):
        return "Night Neon"
    if shot["warmth"]>.055 and shot["luma"]<.8:
        return "Sunset Heat"
    return "Clean Cinematic"


def transition(prev, shot, energy):
    if not prev:
        return "cut"
    u,v = [np.array([s["dx"],s["dy"]]) for s in [prev,shot]]
    if min(np.linalg.norm(u),np.linalg.norm(v))>1 and u@v>.6*np.linalg.norm(u)*np.linalg.norm(v):
        return ("right" if u[0]>0 else "left") if abs(u[0])>=abs(u[1]) else ("down" if u[1]>0 else "up")
    return "dissolve" if energy<.4 and abs(prev["luma"]-shot["luma"])<.2 else "cut"


def propose(shots, music, seconds, fps, width, height, prefs):
    total = round(seconds*fps)
    if total < 1 or seconds > music["duration"]+.001:
        raise ValueError("Use a positive duration covered by the supplied music")
    candidates = [(s,doc) for doc in shots for s in doc["shots"] if s["end"]-s["start"]>.35]
    beats = [b for b in music["beats"] if b["onset"] and 0<b["s"]<seconds]
    cuts = [0]
    for beat in beats:
        f=round(beat["s"]*fps)
        target = prefs.get("shot_seconds", 1.55 if beat["energy"]>.58 else 2.25)
        if f-cuts[-1] >= (target-.15)*fps and total-f>=.65*fps and len(cuts)<len(candidates):
            cuts.append(f)
    cuts.append(total)
    clips,prev=[],None
    for start,stop in zip(cuts,cuts[1:]):
        length=(stop-start)/fps
        energy=min(1,max([b["energy"] for b in beats if start<=b["s"]*fps<stop] or [0]))
        def score(pair):
            s,doc=pair
            span=s["end"]-s["start"]
            return (min(1,span/length)*3 + min(s["detail"]/300,1)
                    - abs(min(1,s["motion"]/9)-energy) - abs(s["luma"]-.48)
                    - (abs(prev["luma"]-s["luma"])*.45 if prev else 0)
                    + .25*(transition(prev,s,energy) not in ("cut","dissolve")))
        if not candidates:
            raise ValueError("No eligible source shots")
        if not prev:
            hooks=[dict(source=d["source"],at=s["start"],score=round(score((s,d)),3),
                        motion=s["motion"],detail=s["detail"]) for s,d in sorted(candidates,key=score,reverse=True)[:2]]
        viable=[pair for pair in candidates if pair[0]["end"]-pair[0]["start"]>=.5*length]
        selected=max(viable or candidates,key=score)
        candidates.remove(selected)
        s,doc=selected
        span=s["end"]-s["start"]
        if span<.5*length:
            raise ValueError("Insufficient shot coverage; shorten the plan or add sources")
        use=min(span,length)
        src=s["start"]+(span-use)*.5
        moving=s["motion"]>2 and energy>.4
        style=prefs.get("style") or choose_style(s,music)
        # Put the slow point on a measured accent, leaving room to recover.
        accents=[b for b in beats if .35<(b["s"]*fps-start)/(stop-start)<.73]
        peak=max(accents,key=lambda b:b["energy"]) if accents else None
        pivot=round((peak["s"]*fps-start)/(stop-start),4) if peak else .55
        clips.append(dict(source=doc["source"],sha256=doc["sha256"],source_in=src,source_out=src+use,
            frames=stop-start,style=style,energy=energy,light=s["luma"],motion=s["motion"],
            transition=transition(prev,s,energy),transition_frames=round(.24*fps),
            speed=[[0,1],[round(pivot*.5,4),1.6],[pivot,.54],[round((1+pivot)/2,4),.82],[1,1]] if moving else [[0,1],[1,1]],
            interpolation="flow" if moving or use<length else "nearest",
            shutter=prefs.get("shutter",90 if moving else 0),grade=prefs.get("grade",1),game_db=-12,
            decision=f"frames {start}:{stop}; light {s['luma']}, motion {s['motion']}, energy {energy:.2f}, {style}"))
        prev=s
    return dict(width=width,height=height,fps=fps,frames=total,clips=clips,titles=[],
                music={"source":music["path"],"sha256":music["sha256"],"db":-4},stems=[],
                 beat_frames=[round(b["s"]*fps) for b in beats],preferences=prefs,opening_candidates=hooks)
