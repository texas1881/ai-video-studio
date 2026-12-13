"""Read back verified exports, compare identical frames and record local scope data."""
import cv2 as cv
import numpy as np
from common import ROOT, digest, read, save


def scope(im):
    # Input is display-referred BGR decoded by OpenCV. Use code value luma, not nits.
    b,g,r=cv.split(im)
    y=cv.transform(im.astype(np.float32),np.array([[.0722,.7152,.2126]],np.float32))
    return dict(y01_y50_y99=np.percentile(y,[1,50,99]).round(2).tolist(),
                rgb_high_fraction=[round(float((c>=253).mean()),6) for c in (r,g,b)],
                shadow_fraction=round(float((y<=2).mean()),6))


def compare(job,versions,indices):
    if not 1<=len(indices)<=30 or len(set(indices))!=len(indices) or min(indices)<0:
        raise ValueError("Choose 1..30 distinct nonnegative frames")
    cols=[]
    report={}
    clock=None
    for version in versions:
        name=f"{job}_v{version:03}"
        src=ROOT/"renders"/(name+".mp4")
        qa=read(ROOT/"projects"/job/f"v{version:03}"/"qa.json")
        if digest(src)!=qa["sha256"]: raise ValueError("Render fingerprint changed")
        video=next(s for s in qa["streams"] if s["codec_type"]=="video")
        if clock is not None and video["avg_frame_rate"]!=clock:
            raise ValueError("Frame rates differ; align timestamps first")
        clock=video["avg_frame_rate"]
        if max(indices)>=int(video["nb_read_frames"]): raise ValueError("Review outside export")
        rows={}
        report[name]=dict(sha256=qa["sha256"],frames={})
        cap=cv.VideoCapture(str(src))
        try:
            # Decode forward to avoid approximate seeking to the previous keyframe.
            for i in range(max(indices)+1):
                if not cap.grab(): raise ValueError(f"Missing frame {i}")
                if i not in indices: continue
                ok,im=cap.retrieve()
                if not ok: raise ValueError(f"Cannot read frame {i}")
                report[name]["frames"][i]=scope(im)
                h,w=im.shape[:2]
                scale=min(384/w,448/h)
                thumb=cv.resize(im,(round(w*scale),round(h*scale)),interpolation=cv.INTER_AREA)
                cell=np.zeros((476,384,3),np.uint8)
                x=(384-thumb.shape[1])//2
                cell[:len(thumb),x:x+thumb.shape[1]]=thumb
                cv.putText(cell,f"v{version:03}   f{i}",(x+5,467),0,.52,(232,232,232),1,cv.LINE_AA)
                rows[i]=cell
        finally:
            cap.release()
        cols.append([rows[i] for i in indices])
    tiles=[np.hstack(pair) for pair in zip(*cols)]
    if len(tiles)%2: tiles.append(np.zeros_like(tiles[0]))
    sheet=np.vstack([np.hstack(tiles[i:i+2]) for i in range(0,len(tiles),2)])
    base=ROOT/"previews"/name
    idx=1
    while (base/f"compare_{idx:03}.jpg").exists() or (base/f"compare_{idx:03}.json").exists(): idx+=1
    out=base/f"compare_{idx:03}.jpg"
    with out.open("xb") as f: f.write(cv.imencode(".jpg",sheet,[cv.IMWRITE_JPEG_QUALITY,96])[1])
    save(out.with_suffix(".json"),dict(fps=clock,order=indices,versions=report))
    print(out)
