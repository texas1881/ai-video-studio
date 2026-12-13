"""Optional, explicit NASA EOL photo ingest for ORBIT. No network during rendering.

Only bounded byte ranges of the five fixed Expedition 61 photo archives are
read. Decode a contiguous take to a lossless vertical intermediate. Never
extract member names, embedded files, credit cards, or videos to the project.
"""
from pathlib import Path
from zipfile import ZipFile
import hashlib
import io
from itertools import islice
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from urllib3.exceptions import HTTPError
import cv2 as cv
import numpy as np
import requests

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"engine"))
from common import BASE, digest, save

BASE_URL="https://eol.jsc.nasa.gov/BeyondThePhotography/CrewEarthObservationsVideos/videos/"
# archive, first photo, length, horizontal framing at the two ends
TAKES={
    "Delta":("Nile-at-Night_ISS061_2019-11",62120,148,.795,.605),
    "Coast":("US-WestCoast_ISS061_2019-11",28562,107,.59,.41),
    "Stars":("NightStars_ISS061_2020-01",110549,119,.43,.37),
    "Arc":("NorthernLights_ISS061_2019-11",50487,181,.62,.45),
    "Clouds":("MeteorShower-Aurora_ISS061_2020-01",118845,178,.48,.415),
    "Dawn":("MeteorShower-Aurora_ISS061_2020-01",119925,87,.62,.67),
}


def fetch(url,span):
    for attempt in range(3):
        try:
            with requests.get(url,headers={"Range":"bytes="+span},stream=True,
                              timeout=60,allow_redirects=False) as r:
                if r.status_code!=206:
                    raise ValueError(f"Range unavailable: {r.status_code}")
                a,b,total=map(int,re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)",r.headers["Content-Range"]).groups())
                if b-a>38000000 or (span!=f"{a}-{b}" and span!=f"-{total-a}"):
                    raise ValueError("Unexpected range")
                data=r.raw.read(b-a+1)
                if len(data)==b-a+1:
                    return a,data
        except (requests.RequestException,HTTPError,OSError,ValueError):
            if attempt==2: raise
    raise ValueError("Incomplete download")


def ingest(name,out):
    folder,first,count,x0,x1=TAKES[name]
    url=f"{BASE_URL}{folder}/{folder}-imgs.zip"
    base,tail=fetch(url,"-262144")
    with ZipFile(io.BytesIO(tail)) as z:
        if len(z.filelist)>1800: raise ValueError("Entry cap")
        photos={}
        for item in z.infolist():
            m=re.fullmatch(r"[\w.-]+/iss061-?e-?(\d{6})\.jpg",item.filename,re.I)
            if not m: continue
            no=int(m[1])
            if no in photos or not (0<item.file_size<8000000 and item.compress_size<8000000
                                     and item.compress_type in (0,8) and not item.flag_bits&1):
                raise ValueError("Invalid photo")
            item.header_offset+=base
            item._end_offset+=base
            photos[no]=item
        dest=out/(name+".mkv")
        hashes={}
        with tempfile.TemporaryDirectory(dir=ROOT/"cache") as work:
            temp=Path(work)/dest.name
            cmd=[*BASE,"-f","rawvideo","-video_size","1080x1920","-pixel_format","bgr24",
                 "-framerate","30","-i","-","-c:v","ffv1","-level","3","-pix_fmt","bgr0",temp]
            def batch(start):
                group=[photos[n] for n in range(start,min(start+8,first+count))]
                a,b=group[0].header_offset,group[-1]._end_offset
                if not 0<b-a<=38000000: raise ValueError("Photo batch size")
                _,chunk=fetch(url,f"{a}-{b-1}")
                return start,group,a,chunk
            with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc, ThreadPoolExecutor(3) as pool:
                starts=iter(range(first,first+count,8))
                queue=[pool.submit(batch,n) for n in islice(starts,3)]
                while queue:
                    start,group,a,chunk=queue.pop(0).result()
                    following=next(starts,None)
                    if following is not None: queue.append(pool.submit(batch,following))
                    # ZipFile.open checks the local header/name and CRC on read.
                    z.fp=io.BytesIO(chunk)
                    for j,item in enumerate(group,start):
                        item.header_offset-=a
                        item._end_offset-=a
                        raw=z.read(item)
                        if not raw.startswith(b"\xff\xd8"): raise ValueError("JPEG required")
                        hashes[str(j)]=hashlib.sha256(raw).hexdigest()
                        frame=cv.imdecode(np.frombuffer(raw,np.uint8),cv.IMREAD_COLOR)
                        if frame is None: raise ValueError("Invalid photo")
                        h,w=frame.shape[:2]
                        crop=round(h*9/16)
                        x=round((x0+(x1-x0)*(j-first)/(count-1))*w-crop/2)
                        x=max(0,min(x,w-crop))
                        im=cv.resize(frame[:,x:x+crop],(1080,1920),interpolation=cv.INTER_AREA)
                        proc.stdin.write(im.tobytes())
                proc.stdin.close()
                if proc.wait(): raise RuntimeError("FFV1 encode")
            temp.rename(dest)
        row=dict(path=dest.relative_to(ROOT).as_posix(),sha256=digest(dest),creator="NASA/JSC, ISS Crew Earth Observations Facility & Earth Science and Remote Sensing Unit",
                 source_url=url,license="NASA informational use; credit NASA",version="ISS061-E",
                 terms="https://www.nasa.gov/nasa-brand-center/images-and-media/",photo_sha256=hashes,
                 crop_centers=[x0,x1],fps=30)
        save(dest.with_suffix(".json"),[row])
        print(name,count,dest.stat().st_size,flush=True)


if __name__=="__main__":
    folder=ROOT/"library"/"iss"
    folder.mkdir(exist_ok=True)
    for key in sys.argv[1:] or TAKES:
        if key not in TAKES: raise ValueError("Unknown take")
        if not (folder/(key+".mkv")).exists():
            ingest(key,folder)
