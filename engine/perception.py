"""Adds visual and rhythmic evidence without modifying the original FFmpeg sampler."""
import subprocess as sp
import sys
from fractions import Fraction
from common import ROOT, asset, audio, digest, probe, read, save
import cv2 as cv
import numpy as np


def rhythm(source):
    import librosa
    sr, hop = 22050, 256
    y = audio(source, sr)[:, 0].copy()
    onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    tempo, ticks = librosa.beat.beat_track(onset_envelope=onset, sr=sr, hop_length=hop, trim=False)
    hits = librosa.onset.onset_detect(onset_envelope=onset, sr=sr, hop_length=hop)
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    high = float(np.percentile(rms, 95))
    import scipy.signal as signal
    low=signal.sosfilt(signal.butter(3,140,fs=sr,output="sos"),y)
    bass=librosa.feature.rms(y=low,hop_length=hop)[0]
    bass/=max(float(np.percentile(bass,95)),1e-6)
    beats = []
    for tick in ticks:
        near = hits[np.abs(hits-tick) <= round(.07*sr/hop)]
        idx = int(near[np.argmin(abs(near-tick))] if near.size else tick)
        if idx >= len(onset) or idx*hop >= len(y):
            continue
        beats.append({"s":round(idx*hop/sr, 5), "onset":bool(near.size),
                      "bass":round(float(max(bass[idx:idx+8],default=0)),3),
                      "energy":round(float(rms[min(len(rms)-1,idx)]/max(high,.00001)), 3)})
    for i,b in enumerate(beats):
        if i>=4 and b["s"]>beats[i-4]["s"]:
            b["local_bpm"]=round(240/(b["s"]-beats[i-4]["s"]),2)
        if i>=4:
            change=b["bass"]-np.mean([x["bass"] for x in beats[i-4:i]])
            if abs(change)>.48:
                b["candidate"]="drop" if change>0 else "break"
    phase=max(range(4),key=lambda i:sum(b["bass"] for b in beats[i::4]))
    return {"path":source.relative_to(ROOT).as_posix(), "sha256":digest(source),
            "downbeat_candidates_4_4":[b["s"] for b in beats[phase::4]],
            "onsets_s":[round(float(t)*hop/sr,5) for t in hits],
            "bpm":round(float(np.asarray(tempo).ravel()[0]), 3), "beats":beats,
            "duration":len(y)/sr, "rms95":high,
            "brightness_hz":float(np.median(librosa.feature.spectral_centroid(y=y, sr=sr)))}


def describe(cap, start, end, fps):
    samples = []
    cap.set(cv.CAP_PROP_POS_MSEC, 1000*start)
    step = max(1, round((end-start)*fps/12))
    prev = None
    for n in range(max(1, round((end-start)*fps))):
        if not cap.grab():
            break
        if n % step:
            continue
        ok, frame = cap.retrieve()
        if not ok:
            break
        h,w=frame.shape[:2]
        ratio=256/max(w,h)
        small = cv.resize(frame, (max(1,round(w*ratio)),max(1,round(h*ratio))), interpolation=cv.INTER_AREA)
        gray = cv.cvtColor(small, cv.COLOR_BGR2GRAY)
        b, _, r = small.mean(axis=(0,1))
        delta = np.zeros(2)
        speed = 0
        if prev is not None:
            flow = cv.calcOpticalFlowFarneback(prev, gray, None, .5, 3, 17, 3, 5, 1.2, 0)
            delta = np.median(flow, axis=(0,1))
            speed = np.percentile(np.linalg.norm(flow, axis=2), 85)
        samples.append([gray.mean()/255, (r-b)/255, *delta, speed, cv.Laplacian(gray,cv.CV_32F).var()])
        prev = gray
    if not samples:
        raise ValueError(f"No video at {start}")
    return {**{k:round(float(x),4) for k,x in zip(
        ["luma","warmth","dx","dy","motion","detail"],np.median(samples, axis=0))},
        "motion_peak_s":round(start+int(np.argmax(np.asarray(samples)[:,4]))*step/fps,4)}


def analyze(source, out):
    from scenedetect import detect, ContentDetector
    src = asset(source)
    info = probe(src)
    vid = next((v for v in info["streams"] if v["codec_type"]=="video"),None)
    if not vid:
        out.mkdir(parents=True, exist_ok=False)
        save(out / "music.json",rhythm(src))
        return
    sp.run([sys.executable,ROOT/"scripts/media_perception.py",src,out],check=True)
    evidence = read(out/"evidence.json")
    fps = float(Fraction(vid["avg_frame_rate"]))
    duration = float(vid.get("duration",info["format"]["duration"]))
    bounds = {0.,duration}
    for start,_ in detect(str(src),ContentDetector(threshold=27, min_scene_len=max(2,round(.3*fps)))):
        t = float(start.seconds)
        if 0 < t < duration-.05:
            bounds.add(t)
    cap = cv.VideoCapture(str(src))
    try:
        shots = [{"start":s,"end":e,**describe(cap,s,e,fps)} for s,e in zip(sorted(bounds),sorted(bounds)[1:])]
        cells=[]
        for shot in shots[:24]:
            lo,hi=shot["start"],shot["end"]
            count=6 if shot["motion"]>2 or hi-lo>10 else 3
            for t in sorted(set([*np.linspace(lo,max(lo,hi-.12),count),shot["motion_peak_s"]])):
                cap.set(cv.CAP_PROP_POS_FRAMES,round(t*fps))
                ok,im=cap.read()
                if not ok: continue
                cell=np.zeros((184,320,3),np.uint8)
                h,w=im.shape[:2]
                k=min(320/w,160/h)
                small=cv.resize(im,(round(k*w),round(k*h)),interpolation=cv.INTER_AREA)
                x=(320-small.shape[1])//2
                cell[:small.shape[0],x:x+small.shape[1]]=small
                cv.putText(cell,f'{round(t*fps)/fps:.2f} s',(8,178),0,.48,(220,230,245),1,cv.LINE_AA)
                cells.append(cell)
        if cells:
            cells.extend([np.zeros_like(cells[0])]*(-len(cells)%3))
            cv.imencode(".jpg",np.vstack([np.hstack(cells[i:i+3]) for i in range(0,len(cells),3)]))[1].tofile(out/"timeline.jpg")
    finally:
        cap.release()
    save(out/"shots.json",{"source":src.relative_to(ROOT).as_posix(),"sha256":digest(src),
         "fps":fps,"shots":shots,"ffmpeg_cuts":evidence["cut_candidates"],"stream":vid,
         "evidence_mode":"OpenCV sampled frames / flow, approximate CFR times; no semantic labels; first 24 shots on sheet",
         "sample_times":[v["seconds"] for v in evidence["frames"]]})
    if evidence["audio"]:
        save(out/"music.json",rhythm(src))
