"""Editable choices, never a hidden runtime stack. The render consumes resolved JSON."""
from common import read, HERE, ROOT, digest
from copy import deepcopy

LOOKS=read(HERE/"looks.json")
MODES={
    # shot target, light grade, dark grade, impact zoom, transition
    "cinematic":(3.2,"Clean Cinematic","Dark Mist",.025,"dissolve"),
    "aesthetic":(2.8,"Dreamy Glow","Winter Lilac",.02,"blur_morph"),
    "automotive":(2.0,"High Contrast","Neon Night",.06,"whip"),
    "velocity":(1.6,"Clean Cinematic","Cold Blue",.075,"zoom_punch"),
    "phonk":(1.8,"Retro Film","Dark Aesthetic",.055,"shake"),
    "hardstyle":(1.3,"Hardstyle","Neon Night",.09,"glitch")
}


def sfx(name,frame,fps,db):
    sound=next(x for x in read(ROOT/"assets/sfx/sounds.json")["sounds"] if x["id"]==name)
    path=ROOT/"assets/sfx"/(name+".wav")
    if digest(path)!=sound["sha256"]: raise ValueError("SFX fingerprint mismatch")
    at=frame/fps-sound["sync"]["at"]
    return {"source":path.relative_to(ROOT).as_posix(),"sha256":sound["sha256"],
            "at":max(0,at),"in":max(0,-at),"db":db,"role":"sfx","sync_frame":frame,
            "sync_s":sound["sync"]["at"]}


def direct(plan,music,mode,prefs):
    _,day,night,zoom,transition=MODES[mode]
    plan["direction"]=mode
    plan["fx"]={"impacts":[],"overlays":[]}
    fps=plan["fps"]
    cursor=0
    used=False
    for clip in plan["clips"]:
        look=prefs.get("look") or (night if clip["light"]<.28 else day)
        clip["look"]=look
        clip["color"]=deepcopy(LOOKS[look])
        clip["grade"]=prefs.get("grade",.22)
        if clip["light"]<.12 and not prefs.get("look"):
            clip["color"]={"gamma":1.16,"saturation":1.1,"highlight_recovery":.4}
            clip["look"]="Low-key rescue"
        clip["decision"]+=f"; {clip['look']}, {mode}"
        if clip["look"] in ("Dreamy Glow","Soft Glow"):
            plan["fx"]["overlays"].append(dict(kind="bloom",start=cursor,end=cursor+clip["frames"],amount=.18))
        beat=next((b for b in music["beats"] if b["onset"] and round(b["s"]*fps)==cursor),{})
        if cursor and not used and beat.get("bass",0)>.7 and clip["motion"]>1:
            if transition!="whip" or clip["transition"] in ("left","right"):
                if transition=="whip":
                    clip["direction"]=-1 if clip["transition"]=="left" else 1
                clip["transition"]=transition
            plan["fx"]["impacts"].append(dict(kind="zoom",frame=cursor,duration=round(fps*.3),amount=zoom))
            plan["stems"].append(sfx("impact-deep-hard",cursor,fps,-12))
            clip["decision"]+="; bass + motion accent"
            used=True
        cursor+=clip["frames"]
