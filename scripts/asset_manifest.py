"""Generate a new, local, measured catalogue. Never infer licences from extensions."""
from pathlib import Path
import hashlib
import json
import subprocess as sp
import sys
import cv2 as cv
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"engine"))
from common import BASE,DESIGN,HERE,asset,digest,probe,read,save
import color,fx
from director import LOOKS,MODES
from picture import transition
from render import composite
import tempfile

SLAY={
 "slay-01-amber":"3413ae50f42db8cd47db069aa074cc9c8f2a2ae0",
 "slay-02-fade":"b5b22b8c70226ebfd06ad2b1d5af9a99786ed693",
 "slay-03-neon":"d4457d962ec8cf6d4f6fe3218f0ed0688fdc9daa",
 "slay-04-film":"546e5b1f19bf2fbd85b0d782d4f46f3f1fc05008",
 "slay-05-portrait":"930281ea509ead2d67a8a0ebce41bd0c0ab8194e"}

GUIDE={
 "CC":("low frequency","SDR only; match shots before look, check clipping","medium"),
 "TXT":("title phrase","hold above UI, inspect local contrast; avoid busy subjects","Remotion"),
 "Transition":("cut or phrase boundary","match screen direction; avoid bright repeats","burst"),
 "Overlay":("texture","combine with neutral grade; avoid stacking noise or lost HUD","medium"),
 "Shader":("impact","use at the accent only; avoid type edges","OpenCL or CPU"),
 "FX":("moving detail","key amount down before a hold; do not stack warps","burst"),
 "Shake":("bass","decay after impact, avoid faces and unstable edges","low"),
 "Zoom":("approach","reserve headroom, avoid cropping action","low"),
 "Velocity":("action peak","flow only within one take, check ±2 frames","high with flow"),
 "Composite":("foreground","use tracked ROI; no semantic guarantee","high"),
 "Font":("local glyphs","verify language coverage; fallback for missing glyphs","low"),
 "SFX":("accent","sync at event, lower under voice","low")}


def main():
    dest=ROOT/"library"
    i=1
    while (dest/f"v{i:03}").exists(): i+=1
    dest=dest/f"v{i:03}"
    dest.mkdir()
    items=[]
    def add(group,name,params,src=None,**meta):
        style,use,cost=GUIDE[group]
        raw=json.dumps(params,sort_keys=True).encode()
        row=dict(category=group,name=name,parameters=params,style=style,use=use,cost=cost,
                 version="AVS-1",creator="AI-Video-Studio",license="project-local original",
                 source_url="engine/",format="JSON",dependencies=["OpenCV","NumPy"],
                 validation="not individually rendered",compatibility="local",
                 sha256=hashlib.sha256(raw).hexdigest())
        if src:
            row.update(path=src.relative_to(ROOT).as_posix(),sha256=digest(src),format=src.suffix[1:])
        row.update(meta)
        items.append(row)
        return row
    for name,spec in DESIGN["fonts"].items():
        src=ROOT/"assets/fonts"/spec["path"]
        terms=src.parent/("LICENSE.txt" if name=="marker" else "OFL.txt")
        add("Font",name,spec,src,creator=spec["family"],license=spec["license"],
            version="97b86ff6f36da243cc5de16185f9e82eebec2970",terms=terms.relative_to(ROOT).as_posix(),
            source_url="https://github.com/google/fonts",dependencies=["local font face"])
    titles=[]
    for name,spec in DESIGN["typography_presets"].items():
        titles.append(add("TXT",name,spec,source_url="engine/design.json",dependencies=["Remotion 4.0.549","Chrome",spec.get("font")]))
    for sound in read(ROOT/"assets/sfx/sounds.json")["sounds"]:
        src=ROOT/"assets/sfx"/(sound["id"]+".wav")
        if not src.is_file(): continue
        if digest(src)!=sound["sha256"]: raise ValueError("SFX mismatch")
        add("SFX",sound["id"],dict(sync=sound["sync"],db=-10),src,
            creator="Wyzowl",license="CC0-1.0",terms="assets/sfx/LICENSE",version="1.0.0",
            source_url="https://github.com/wyzowl/sfx-kit/blob/92780e7ab0cdfb557497a988089c47f46e8c7412/"+sound["file"],
            use=sound["use_for"],avoid=sound["avoid_for"],style=sound["character"],dependencies=["FFmpeg"])
    cap=cv.VideoCapture(str(asset("library/iss/Delta.mkv")))
    def frame(n):
        cap.set(1,n)
        ok,im=cap.read()
        if not ok: raise ValueError("No reference frame")
        return cv.resize(im,(180,320),interpolation=cv.INTER_AREA)
    a,b=frame(106),frame(14)
    cells=[]
    def tile(name,image,row=None):
        cell=cv.copyMakeBorder(image,0,28,0,0,cv.BORDER_CONSTANT,value=(21,17,13))
        cv.putText(cell,name[:26],(4,337),0,.35,(248,244,231),1,cv.LINE_AA)
        if row is not None:
            row.update(validation="rendered single sample; no temporal certification",tile=len(cells),
                       sample_delta=float(cv.absdiff(image,a).mean()))
        cells.append(cell)
    tile("SOURCE / ISS061",a)
    for row in read(ROOT/"library/looks/sources.json"):
        src=asset(row["path"])
        r=add("CC",src.stem,{"lut":row["path"],"mix":.45},src,**row)
        tile(src.stem.replace("Clipabay - ",""),color.apply_uint8(a,r["parameters"]),r)
    for name,sha in SLAY.items():
        src=ROOT/"assets/luts"/(name+".cube")
        if hashlib.sha1(f"blob {src.stat().st_size}\0".encode()+src.read_bytes()).hexdigest()!=sha:
            raise ValueError("LUT blob mismatch")
        row=add("CC",name,{"lut":src.relative_to(ROOT).as_posix(),"mix":.4},src,
                version="a1709044efe115640dde1dee17d4185fc059af0d",creator="slaycamera.com",
                license="CC BY 4.0",terms="assets/luts/LICENSE",source_url="https://github.com/slaycamera/luts",
                profile="normalized SDR test; camera profile unverified",compatibility="review only")
        tile(name,color.apply_uint8(a,row["parameters"]),row)
    for name,spec in LOOKS.items():
        row=add("CC",name,spec,source_url="engine/looks.json",profile="normalized SDR")
        tile(name,color.apply_uint8(a,spec),row)
    for name in fx.OVERLAY_KINDS:
        if name in ("safe_area","letterbox"): continue
        spec={"kind":name,"amount":.38}
        cat="Shader" if name=="prism" else "Overlay" if name in ("dust","film_grain","scanlines","vhs","vignette","particles","light_leak") else "FX"
        row=add(cat,name,spec,source_url="engine/prism.cl" if name=="prism" else "engine/fx.py")
        tile(name,fx.overlay(a,{"fx":{"overlays":[spec]}},5,30),row)
    for name in fx.TRANSITION_KINDS:
        row=add("Transition",name,{"transition":name,"transition_frames":0 if name=="cut" else 8})
        tile(name,transition(a,b,.5,name) if name!="cut" else b,row)
    for name,spec in {"drift":{"amount":.005,"frequency":4},"bass":{"amount":.022,"frequency":11,"damping":6},
                      "lateral":{"x":1,"y":0,"amount":.012,"frequency":9}}.items():
        add("Shake",name,{"camera":{"shake":spec}})
    add("Zoom","settle",{"camera":{"zoom":{"keys":[[0,1.18],[.42,1],[.64,1.025],[1,1]]}}})
    add("Velocity","brake",{"speed_bezier":[[0,1.45,[.4,0,.7,1]],[.52,.65,[.2,0,.65,1]],[1,1.1]]})
    add("Velocity","launch",{"speed_bezier":[[0,.95,[.26,0,.46,1]],[.6,.85,[.45,0,.8,1]],[1,2.15]]})
    add("Velocity","replay",{"reverse":True},use="Short inserts only; 512 MiB reverse cap. Game audio reverses.")
    add("Velocity","hold",{"freeze":[8,13]},use="At least 14 frames including handles; game sound mutes during hold.")
    add("Velocity","step",{"stutter":2},use="Brief rhythmic inserts; affects picture only.")
    add("FX","trail",{"echo":.22},use="Clip property, not an overlay. Avoid on fast detailed faces.")
    add("Composite","foreground",{"occlusion":{"mode":"combined_subject","strength":.85}})
    cols=7
    cells.extend([np.zeros_like(cells[0])]*(-len(cells)%cols))
    atlas=np.vstack([np.hstack(cells[j:j+cols]) for j in range(0,len(cells),cols)])
    cv.imencode(".jpg",atlas,[cv.IMWRITE_JPEG_QUALITY,95])[1].tofile(dest/"atlas.jpg")
    out=dest/"motion.mp4"
    cap.set(1,0)
    with sp.Popen([*BASE,"-f","rawvideo","-pix_fmt","bgr24","-s","540x960","-r","30","-i","-",
                   "-c:v","libx264","-crf","16","-pix_fmt","yuv420p","-movflags","+faststart",out],stdin=sp.PIPE) as enc:
        for j in range(90):
            ok,im=cap.read()
            if not ok: raise ValueError("Source ended")
            small=cv.resize(im,(180,320),interpolation=cv.INTER_AREA)
            k=(j%30)/29
            tiles=[transition(small,b,k,name) for name in fx.NEW_KINDS]
            enc.stdin.write(np.vstack([np.hstack(tiles[q:q+3]) for q in (0,3,6)]).tobytes())
        enc.stdin.close()
        if enc.wait(): raise RuntimeError("Preview encode")
    cap.release()
    if int(probe(out,True)["streams"][0]["nb_read_frames"])!=90: raise ValueError("Atlas timing")
    # One settled frame per preset. Render individual titles in one composition,
    # never install fonts or use remote font URLs.
    with tempfile.TemporaryDirectory(dir=ROOT/"cache") as work:
        gfx=Path(work)/"proof.json"
        overlays=Path(work)/"overlays"
        samples=[dict(text="YÖRÜNGE",start=i*30,end=(i+1)*30,preset=row["name"],
                      style="Clean Cinematic",x=.19,y=.23) for i,row in enumerate(titles)]
        save(gfx,dict(width=360,height=640,frames=len(titles)*30,fps=30,titles=samples))
        sp.run(["node",HERE/"overlay.mjs",gfx,overlays,"--stills"],cwd=HERE,check=True)
        cells_txt=[]
        base=cv.resize(a,(360,640))
        for j,row in enumerate(titles):
            sample=composite(base,overlays/f"{j*30+15}.png",glass_spec=row["parameters"].get("glass"))
            if np.array_equal(sample,base): raise ValueError("Invisible title preview")
            tile_image=cv.resize(sample,(252,448),interpolation=cv.INTER_AREA)
            cv.putText(tile_image,row["name"],(8,432),0,.48,(240,244,255),1,cv.LINE_AA)
            cells_txt.append(tile_image)
            row.update(validation="single Remotion frame; verify on target footage",title_tile=j)
        cells_txt.extend([np.zeros_like(cells_txt[0])]*(-len(cells_txt)%4))
        sheet=np.vstack([np.hstack(cells_txt[j:j+4]) for j in range(0,len(cells_txt),4)])
        cv.imencode(".jpg",sheet,[cv.IMWRITE_JPEG_QUALITY,97])[1].tofile(dest/"type.jpg")
    save(dest/"manifest.json",dict(items=items,modes=MODES,atlas="atlas.jpg",columns=cols,
            typography=dict(path="type.jpg",columns=4,sha256=digest(dest/"type.jpg")),
            atlas_sha256=digest(dest/"atlas.jpg"),
            build={p.name:digest(p) for p in HERE.iterdir() if p.suffix in (".py",".mjs",".jsx",".json",".cl")},
            motion=dict(path="motion.mp4",sha256=digest(out),grid=fx.NEW_KINDS),
            credits="Image courtesy of the Earth Science and Remote Sensing Unit, NASA Johnson Space Center. https://eol.jsc.nasa.gov/ | LUTs by slaycamera.com (CC BY 4.0, https://creativecommons.org/licenses/by/4.0/), applied at reduced intensity."))
    print(dest,len(items))


if __name__=="__main__": main()
