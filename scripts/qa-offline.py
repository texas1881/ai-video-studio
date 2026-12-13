"""Independent portable FFmpeg test, never dispatches Adobe operations."""
import array
import json
from pathlib import Path
from subprocess import check_output

root = Path(__file__).resolve().parents[1]
bin_dir = root / "tools/ffmpeg/ffmpeg-9.1-essentials_build/bin"
src = root / "assets/Premiere_QA_120bpm.mp4"
out = root / "renders/QA_120_offline_v2.mp4"
proof = root / "previews/QA_120_offline_v2.json"
sheet = root / "previews/QA_120_offline_v2.jpg"
if any(p.exists() for p in (out, proof, sheet)):
    raise SystemExit("Choose unused output names before repeating this test")

def ff(*a):
    return check_output([bin_dir / "ffmpeg.exe", "-v", "error", "-xerror", "-n", *a])

# Allow 6 frames of overlap per transition. Preserve flash phase on the 15-frame grid.
graph = []
for i, (start, end) in enumerate([(0,66), (105,171), (60,120)]):
    video = f"[0:v]trim=start_frame={start}:end_frame={end},setpts=PTS-STARTPTS"
    if i == 1:
        video += (",zoompan=z='1+0.08*pow(sin(PI*on/65),2)':x='iw/2-iw/zoom/2':"
                  "y='ih/2-ih/zoom/2':d=1:s=1920x1080:fps=30")
    graph.append(video + f",settb=1/30,format=yuv444p[v{i}]")
    graph.append(f"[0:a]atrim=start_sample={1600*start}:end_sample={1600*end},asetpts=PTS-STARTPTS[a{i}]")
graph.extend([
    "[v0][v1]xfade=transition=fade:duration=0.2:offset=2[v01]",
    "[v01][v2]xfade=transition=wipeleft:duration=0.2:offset=4,"
    "eq=contrast=1.035:saturation=0.92,colorbalance=bs=0.04:rs=-0.02,format=yuv420p[v]",
    "[a0][a1]acrossfade=d=0.2[a01]",
    "[a01][a2]acrossfade=d=0.2,volume=-3dB,afade=t=out:st=5.8:d=0.2[a]"
])
ff("-i",src,"-filter_complex",";".join(graph),"-map","[v]","-map","[a]","-c:v","libx264",
   "-preset","veryfast","-crf","16","-c:a","aac","-b:a","192k","-movflags","+faststart",out)
info = json.loads(check_output([bin_dir/"ffprobe.exe","-v","error","-count_frames","-show_entries",
    "stream=codec_type,codec_name,width,height,avg_frame_rate,duration,nb_read_frames,channels,sample_rate",
    "-of","json",out]))
v,a = info["streams"]
if (v["width"],v["height"],v["avg_frame_rate"],v["nb_read_frames"],v["codec_name"],a["codec_name"],a["sample_rate"],a["channels"]) != (1920,1080,"30/1","180","h264","aac","48000",2):
    raise ValueError(info)
if any(abs(float(s["duration"])-6)>.001 for s in [v,a]):
    raise ValueError(info)
# Read a corner inside the white test patch even at peak zoom.
pixels = ff("-i",out,"-vf","crop=32:32:10:10,scale=1:1,format=gray","-f","rawvideo","-")
pcm = array.array("h",ff("-i",out,"-ac","1","-ar","48000","-f","s16le","-"))
flashes = [i for i,x in enumerate(pixels) if x>235 and (not i or pixels[i-1]<=235)]
attacks = []
for i,x in enumerate(pcm):
    if abs(x)>2400 and (not attacks or i-attacks[-1]>9600):
        attacks.append(i)
if flashes != list(range(0,180,15)) or len(attacks)!=12:
    raise ValueError((flashes,attacks))
delta = max(abs(f*1600-i)/48 for f,i in zip(flashes,attacks))
if delta > 1000/30:
    raise ValueError(delta)
info.update(renderer="FFmpeg only",flashes=flashes,attack_samples=attacks,max_delta_ms=delta,
            bytes=out.stat().st_size)
proof.write_text(json.dumps(info,indent=2))
ff("-i",out,"-vf","select='eq(n,0)+eq(n,59)+eq(n,63)+eq(n,92)+eq(n,123)+eq(n,179)',scale=320:180,tile=3x2","-frames:v","1",sheet)
print(info)
