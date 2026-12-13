"""Sample-aligned timeline mix. Game audio follows the picture clock (varispeed)."""
import json
import re
import subprocess as sp
from common import BASE, asset, audio
import numpy as np

SR=48000


def gain(db):
    if not -100 <= db <= 12:
        raise ValueError("Stem gain outside -100..12 dB")
    return 10**(db/20)


def mix(plan,segments,work):
    fps=plan["fps"]
    n=round(plan["frames"]*SR/fps)
    bed=np.zeros((n,2),np.float32)
    voice=np.zeros_like(bed)
    for stem in ([plan["music"]] if plan.get("music") else [])+plan.get("stems",[]):
        start=round(stem.get("at",0)*SR)
        if not 0<=start<n:
            raise ValueError("Stem outside timeline")
        raw=audio(asset(stem["source"]),SR,2,stem.get("in",0),min((n-start)/SR,stem.get("length",n/SR)))
        bus=voice if stem.get("role")=="voice" else bed
        raw=raw[:n-start]
        if len(raw)==0:
            raise ValueError("Empty audio stem")
        if stem.get("role")=="sfx":
            raw=raw.copy()
            size=min(len(raw)//2,round(SR*.012))
            if size:
                raw[:size]*=np.linspace(0,1,size)[:,None]
                raw[-size:]*=np.linspace(1,0,size)[:,None]
        bus[start:start+len(raw)]+=raw*gain(stem.get("db",-6))
    for clip,offset,curve,left,right,has_audio,_ in segments:
        if not has_audio or clip.get("game_db") is None:
            continue
        size=clip["source_out"]-clip["source_in"]
        raw=audio(asset(clip["source"]),SR,2,clip["source_in"],size)
        if clip.get("reverse"):
            raw=raw[::-1]
        if len(raw)<2:
            raise ValueError("Missing game audio in selected range")
        first=round(offset*SR/fps)
        length=round((offset+len(curve)-1)*SR/fps)-first
        t=np.arange(length)
        mapped=np.interp(t,np.linspace(0,length,len(curve)),curve)*len(raw)
        fade_in=max(.006,left/fps)*SR
        fade_out=max(.006,right/fps)*SR
        envelope=np.minimum(1,np.minimum(t/fade_in,(length-1-t)/fade_out))*gain(clip["game_db"])
        if clip.get("freeze"):
            a,b=np.array(clip["freeze"])*SR/fps
            envelope*=np.clip(np.maximum(a-t,t-b)/(.008*SR),0,1)
        for channel in range(2):
            bed[first:first+length,channel]+=np.interp(mapped,np.arange(len(raw)),raw[:,channel])*envelope
    if not (bed.any() or voice.any()):
        return None
    if voice.any():
        # Smooth attack/release sidechain on 10 ms windows.
        chunks=np.array_split(voice,max(1,round(n/480)))
        g=1.
        env=[]
        for window in chunks:
            target=.19 if np.mean(window**2)>.00015 else 1.
            g+=(target-g)*(.48 if target<g else .035)
            env.append(g)
        bed*=np.interp(np.arange(n),np.linspace(0,n,len(env)),env)[:,None]
    combined=bed+voice
    end=min(n,max(1,round(plan.get("fade_out_s",.12)*SR)))
    if plan.get("fade_in_s"):
        start=min(n,round(plan["fade_in_s"]*SR))
        combined[:start]*=np.linspace(0,1,start)[:,None]
    combined[-end:]*=np.linspace(1,0,end)[:,None]
    raw=work/"mix.f32"
    combined.astype("<f4").tofile(raw)
    target=plan.get("lufs",-14)
    if not -30<=target<=-10:
        raise ValueError("LUFS target outside -30..-10")
    spec=f"loudnorm=I={target}:TP=-2:LRA=11"
    args=[*BASE,"-f","f32le","-ar",str(SR),"-ac","2","-i",raw]
    result=sp.run([*args,"-v","info","-af",spec+":print_format=json","-f","null","-"],
                  capture_output=True,check=True)
    measured=json.loads(re.findall(rb'\{\s*"input_i".*?\}',result.stderr,re.S)[-1])
    if not np.isfinite(float(measured["input_i"])):
        raise ValueError("No measurable loudness; verify stems")
    for key in ("i","tp","lra","thresh"):
        spec+=f":measured_{key.upper() if key!='thresh' else key}={measured['input_'+key]}"
    spec+=f":offset={measured['target_offset']}:linear=true,aresample=48000,apad,atrim=end_sample={n}"
    wav=work/"mix.wav"
    sp.run([*args,"-af",spec,"-c:a","pcm_s24le",wav],check=True)
    return wav
