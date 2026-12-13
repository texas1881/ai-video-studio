"""Local, non-executing package inspection. No AE runtime or plugin loader."""
from pathlib import Path, PureWindowsPath
from collections import Counter
import os, re, struct, math, hashlib, unicodedata, zipfile
from common import ROOT, save, digest

PRODUCTS={
    "solo":("Solo.aeppp","osA6k","AE 2021+, 1080 square; @solo.aep. No standalone redistribution clearance."),
    "modernnat":("Modernnat","SqbiE","80K giveaway: feel free to use in edits, credit appreciated. No redistribution clearance."),
    "madsturn":("Madsturn","ixabL","AE only; TikTok @mad_sturn or Instagram @mads.sturn"),
    "cazully":("Luciqenz / Cazully","UAncC","Use in edits; credit Luciqenz on TikTok. No resale or redistribution inferred."),
    "bully":("Bully","pKekM","AE presets; commercial plugin dependencies."),
    "lambo":("poxwed","Siq6M","AE project; clip and song rights unverified.")}
LIMIT=64*1024**2
REVIEWED={
    "576892efd2a8a7a96e54397f530bd58fe004d63d162d40c2a3db14f9880fd415":"lc_selector",
    "5ff0212429229d7f02467118d303a2fba610697f6cf45c64b0fc96906076d385":"lc_light",
    "8c4bcf6273d72a4023f117aabd8460d9faf47c8aa5bc631916be45435d981626":"lc_velocity",
    "a3b88330a0178e56305d968522a14aad409a8906472005373afdb94d14ecdf9a":"lc_release",
    "5892a77886cb7019feaee352b49a633fe6697c53fe0257e3aa5413b64f2d318f":"mn_recoil_y",
    "09d704454effcbc1c8a37843612d0545b46a0bad782c563bed669c06fa857005":"mn_recoil_x",
    "cf1e1f1cd9c8abd7f9c470ca33ce9678b48026e02fa8c8720b3ca298297780cb":"mn_willow",
    "5705611dd1b6bb1648e784aa69f0f006a08fec40262cdc52809c66a7af2724d1":"mn_sulani"}


def adapt(data):
    """Extract only reviewed numerical channels. No dependency on the display filename."""
    key=REVIEWED[hashlib.sha256(data).hexdigest()]
    doc=rifx(data)
    def props(name):
        return [p for p in doc["properties"] if p["match"]==name]
    def value(name,index=0):
        return props(name)[index]["raw_doubles"][0]
    def curve(name,gain=1):
        keys=props(name)[0]["keys"]
        start=keys[0]["tick"]
        return [[(k["tick"]-start)/(keys[-1]["tick"]-start),round(k["value"][0]*gain,7)] for k in keys]
    target="clip"
    if key=="lc_velocity":
        keys=props("ADBE Timewarp-0003")[0]["keys"]
        points=curve("ADBE Timewarp-0003",.01)
        for a,b,v in zip(keys,keys[1:],points):
            v.append([a["out_influence"][0],0,1-b["in_influence"][0],1])
        params=dict(speed_bezier=points)
        loss="Timewarp speed ratios and influence X; zero end slopes, duration normalized to trim; no AE motion estimation"
    elif key=="lc_release":
        params=dict(camera=dict(zoom=dict(keys=curve("ADBE Scale")),rotation=curve("ADBE Rotate Z",-1)))
        loss="X scale and Z rotation; no Z scale, duration normalized, smoothstep in place of temporal tangents"
    elif key.startswith("mn_recoil"):
        x=key.endswith("x")
        params={"camera":{"pan_"+key[-1]:curve("S_BlurMoCurves-0053" if x else "S_BlurMoCurves-0054",.018/125),
                          "motion_samples":3,"shutter":.55}}
        loss="Offset ratios and spacing only, peak 1.8% canvas; optical algorithm replaced by affine shutter sampling"
    elif key in ("mn_sulani","mn_willow"):
        color=dict(vibrance=value("ADBE Vibrance-0001")/100,saturation=1+value("ADBE Vibrance-0002")/100)
        if props("ADBE Brightness & Contrast 2-0001"):
            color.update(exposure=value("ADBE Brightness & Contrast 2-0001")/150,
                         contrast=1+value("ADBE Brightness & Contrast 2-0002")/600)
        params=dict(color=color)
        loss="Vibrance/saturation with local HLS, scaled brightness and contrast if present; no Looks, hue pack, vignette or sharpening"
    elif key=="lc_selector":
        target="title"
        selectors=props("ADBE Text Percent Offset")
        span=selectors[-1]["keys"][-1]["tick"]
        params=dict(selector_windows=[[k["tick"]/span for k in s["keys"]] for s in selectors],stagger=False)
        loss="Two 0-opacity ramp selectors; normalized offset windows. Custom smooth per-glyph falloff"
    else:
        target="title"
        params=dict(shade_passes=[dict(opacity=value("ADBE Drop Shadow-0002",j)/255,
            angle=value("ADBE Drop Shadow-0003",j),distance=value("ADBE Drop Shadow-0004",j),
            softness=value("ADBE Drop Shadow-0005",j)) for j in range(2)],
            neon=dict(radius=value("ADBE Glo2-0003")*.14,intensity=value("ADBE Glo2-0004"),
                      color="pink",secondary="violet",pulse_on_beat=True))
        loss="Dual shadows scaled to mobile, glow radius compressed and recoloured, no Hue/Saturation or AE transfer function"
    return dict(id=key,target=target,parameters=params,loss=loss)


def safe(name):
    p=PureWindowsPath(name)
    if (not p.parts or p.anchor or len(name)>600 or any(
        s in (".","..") or s.rstrip(" .")!=s or PureWindowsPath(s).is_reserved()
        or re.search(r'[:*?<>|\x00-\x1f"]',s) for s in p.parts)):
        raise ValueError("Unsafe member")
    return unicodedata.normalize("NFC",p.as_posix()).casefold()


def members(path):
    # Never let an archive choose an output path, even for safe-looking names.
    os.environ["LIBARCHIVE"]=r"C:\Windows\System32\archiveint.dll"
    import libarchive
    if path.suffix.lower()==".zip":
        with zipfile.ZipFile(path) as z:
            for i in z.infolist():
                if i.flag_bits&1 or i.file_size>150*max(i.compress_size,1):
                    raise ValueError("Encrypted or high compression")
    total=0
    seen=set()
    with libarchive.file_reader(str(path)) as archive:
        for idx,entry in enumerate(archive):
            key=safe(entry.pathname)
            if idx>=4096 or key in seen: raise ValueError("Duplicate or entry budget")
            seen.add(key)
            if entry.isdir: continue
            if not entry.isfile or entry.linkpath or not 0<=entry.size<=LIMIT:
                raise ValueError("Unsafe type or length")
            total+=entry.size
            if total>min(512*1024**2,path.stat().st_size*150): raise ValueError("Expansion budget")
            data=bytearray()
            for block in entry.get_blocks():
                if len(data)+len(block)>entry.size: raise ValueError("Length overflow")
                data.extend(block)
            if len(data)!=entry.size: raise ValueError("Short member")
            yield entry.pathname,bytes(data)


def rifx(data):
    """Bounded big endian IFF walk. No expression text, paths or plugin blobs exported."""
    if data[:4]!=b'RIFX' or data[8:12] not in (b'FaFX',b'Egg!'): raise ValueError("Not AE RIFX")
    matches=[]; paths=[]; properties=[]; unknown=Counter(); nodes=0
    def walk(at,end,depth,context="",path=None):
        nonlocal nodes
        if depth>64: raise ValueError("Deep RIFX")
        count=size=kind=0
        while at+8<=end:
            nodes+=1
            tag,n=struct.unpack_from(">4sI",data,at)
            at+=8
            if nodes>300000 or at+n>end: raise ValueError("Bad RIFX extent")
            if tag in (b'LIST',b'RIFX'):
                sub=data[at:at+4]
                if sub==b'tdsp':
                    row=[]
                    walk(at+4,at+n,depth+1,context,row)
                    if row and row[-1]!="ADBE End of path sentinel": paths.append(row)
                else:
                    if sub==b'tdbs' and not context and len(properties)<len(paths):
                        context=paths[len(properties)][-1]
                    walk(at+4,at+n,depth+1,context,path)
                    if sub==b'tdbs': context=""
            elif tag==b'tdmn':
                context=data[at:at+min(n,128)].split(b'\0')[0].decode("utf8","replace")
                if path is not None: path.append(context)
                if context: matches.append(context)
            elif tag==b'lhd3' and n>=24:
                count,_,size,kind=struct.unpack_from(">4I",data,at+8)
            elif tag==b'ldat':
                if kind==4 and size in (48,88,128) and 0<count<=4096 and n==count*size:
                    dims=(size-8)//40
                    keys=[]
                    for pos in range(at,at+n,size):
                        tick,inc,out,flags=struct.unpack_from(">iBBH",data,pos)
                        nums=struct.unpack_from(">"+str(5*dims)+"d",data,pos+8)
                        if not all(math.isfinite(v) for v in nums): raise ValueError("Invalid key")
                        keys.append(dict(tick=tick,interp=[inc,out],flags=flags,**{
                            k:nums[i*dims:(i+1)*dims] for i,k in enumerate(
                            ("value","in_speed","in_influence","out_speed","out_influence"))}))
                    properties.append(dict(match=context,keys=keys))
                else: unknown[f"ldat:{kind}/{size}"]+=1
            elif tag==b"cdat" and n in (8,16,24,32,40) and context:
                vals=struct.unpack_from(">"+str(n//8)+"d",data,at)
                if all(math.isfinite(v) and abs(v)<1e10 for v in vals):
                    properties.append(dict(match=context,raw_doubles=vals))
            elif tag in (b'Utf8',b'tdexp',b'tdta'): unknown[tag.decode()]+=1
            at+=n+n%2
    end=8+int.from_bytes(data[4:8],"big")
    if end<12 or end>len(data): raise ValueError("Invalid root length")
    if end<len(data): unknown["trailing_bytes"]=len(data)-end
    walk(12,end,0)
    chain=[row[-1] for row in paths if row]
    if not chain:
        chain=list(dict.fromkeys(x for x in matches if re.search(r'^(MB |S_|BCC|RE:|Twixtor|ADBE )',x) and not re.search(r'-\d{4}',x)))
    return dict(chain=chain,paths=paths,properties=properties,opaque=dict(unknown),
                dependencies=list(dict.fromkeys(x for x in chain if not x.startswith("ADBE "))),
                losses=["raw ticks, no inferred FPS","opaque expressions/plugin data; spatial tangents, color packing and layer links not reproduced"])


def category(name):
    for k,pattern in [('TXT','text|txt|watermark'),('Velocity','twix|velocity|speed ramp'),('Shake','shake'),
                      ('Zoom','zoom'),('CC',r'\bcc\b|ccs|color correct|colouring|bully tint'),('Transition','swipe|transition|fade|panning|pannig|slide|warp (in|out)|ripple'),
                      ('Mask','mask')]:
        if re.search(pattern,name,re.I): return k
    return "FX"


def inspect(source,folder):
    source=Path(source).resolve()
    if not source.is_dir() or not source.is_relative_to(ROOT/"vendor") and not source.is_relative_to(ROOT/"downloads"):
        raise ValueError("Inspect a workspace vendor/ or downloads/ folder")
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=False)
    rows=[];archives=[]
    for f in sorted(source.rglob("*")):
        if f.is_symlink() or f.is_junction() or not f.resolve().is_relative_to(source.resolve()):
            raise ValueError("Linked input")
        if f.is_dir(): continue
        if f.stat().st_size>LIMIT: raise ValueError("Pack too large")
        pkg=next((k for k in PRODUCTS if k in f.name.lower()),"cazully" if "Luciqenz" in f.name else None)
        producer,code,terms=PRODUCTS.get(pkg,("unconfirmed","","review only"))
        container=f.relative_to(source).as_posix()
        archive=f.suffix.lower() in ('.zip','.rar','.7z')
        if archive: archives.append(dict(file=container,sha256=digest(f)))
        for name,data in members(f) if archive else [(container,f.read_bytes())]:
            sha=hashlib.sha256(data).hexdigest(); ext=Path(name).suffix.lower()
            row=dict(source=container,member=name,original=Path(name).stem,package=pkg,producer=producer,
                     sha256=sha,url="https://payhip.com/b/"+code if code else None,license=terms,
                     backend=None,status="reference-only",verification="inspection only",format=ext)
            rows.append(row)
            if Path(name).name.startswith("._") or "__MACOSX/" in name:
                row.update(category="metadata",status="unsupported");continue
            cat={".mp4":"Overlay" if pkg=="solo" else "Footage",".mov":"Overlay",".mp3":"SFX" if pkg=="solo" else "Music",
                 ".wav":"SFX",".aep":"Project",".txt":"Notes",".png":"Guide",".ttf":"Font",".otf":"Font",
                 ".cube":"CC",".3dl":"CC",".xml":"XML",".aepx":"Project"}.get(ext)
            row["category"]=category(name) if ext==".ffx" else cat or "Other"
            if "cc snowfall" in name.casefold(): row["category"]="FX"
            if not cat and ext!=".ffx" or data[:2]==b'MZ':
                row.update(status="unsupported");continue
            dest=folder/(sha+".bin")
            if not dest.exists():
                with dest.open("xb") as out: out.write(data)
            if digest(dest)!=sha: raise ValueError("Staging mismatch")
            # Inventory stays valid wherever the staging folder lives: store the
            # member path relative to the inventory itself, not to the workspace.
            row["staged"]=dest.name
            if ext in (".ffx",".aep"):
                try: row.update(rifx(data))
                except ValueError as exc: row.update(status="unsupported",losses=[str(exc)])
                if sha in REVIEWED:
                    patch=adapt(data)
                    row.update(status="adapted",backend="Remotion" if patch["target"]=="title" else "OpenCV",**patch)
                elif row.get("dependencies"):
                    row["status"]="unsupported"
            elif row["category"] in ("SFX","Overlay","Guide","Notes") and pkg=="solo":
                # Free editing pack published for use inside edits; credit @solo.aep.
                # No redistribution rights are inferred and nothing is re-uploaded.
                row.update(status="usable-with-credit",
                           license="Free editing pack for use in edits; credit @solo.aep. No redistribution clearance.")
            elif row["category"] in ("Music","Footage"):
                # Lambo project media: the slowed/reverb song and the creator's clips
                # carry no reuse grant. Held for review, never mixed into delivery.
                row.update(status="blocked",
                           license="Unverified third-party rights (song/footage). Review only.")
            else:
                # Data/research files with no reuse claim: inventoried for reference.
                row["status"]="reference-only"
    report=dict(archives=archives,items=rows,counts={field:Counter(r[field] for r in rows)
              for field in ("category","package","status","format")})
    save(folder/"inventory.json",report)
    print(report["counts"])
