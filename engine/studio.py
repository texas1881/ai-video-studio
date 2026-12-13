"""Project-local analysis, editorial proposal, render and explicit preference memory."""
import argparse
import datetime as dt
import json
import re
from common import ROOT, DESIGN, read, save
from director import direct,MODES,LOOKS


def job_id(name):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", name) or name.lower()=="studio":
        raise argparse.ArgumentTypeError("Use a short alphanumeric project slug, not 'studio'")
    return name


def memory(job):
    return ROOT/"projects"/job/"preferences.jsonl"


def preferences(job):
    prefs={}
    for scope in ["studio",job]:
        file=memory(scope)
        if not file.exists():
            continue
        for line in file.read_text("utf8").splitlines():
            record=json.loads(line)
            key=record["key"]
            if record["value"] is None:
                prefs.pop(key,None)
            else:
                prefs[key]=record["value"]
    return prefs


def feedback(args):
    value=args.value
    if value=="reset":
        value=None
    elif args.key=="style":
        if value not in DESIGN["styles"]:
            raise ValueError("Unknown style")
    elif args.key in ("look","direction","title"):
        if value not in {"look":LOOKS,"direction":MODES,"title":DESIGN["typography_presets"]}[args.key]:
            raise ValueError("Unknown preset")
    else:
        lo,hi={"shutter":(0,360),"shot_seconds":(.4,15),"grade":(0,1.5)}[args.key]
        value=float(value)
        if not lo<=value<=hi:
            raise ValueError(f"Expected {lo}..{hi}")
    target=memory("studio" if args.studio else args.job)
    target.parent.mkdir(parents=True,exist_ok=True)
    item=dict(time=dt.datetime.now(dt.timezone.utc).isoformat(),project=args.job,
              reference=args.reference,note=args.note,key=args.key,value=value)
    with target.open("a",encoding="utf8") as f:
        f.write(json.dumps(item,ensure_ascii=False)+"\n")
    print(target)


def main():
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="action",required=True)
    packs_cmd=sub.add_parser("inspect-packs")
    packs_cmd.add_argument("source")
    packs_cmd.add_argument("label")
    tm=sub.add_parser("timeline-migrate")
    tm.add_argument("file")
    td=sub.add_parser("timeline-diff")
    td.add_argument("left")
    td.add_argument("right")
    sub.add_parser("doctor")
    sub.add_parser("benchmark")
    res=sub.add_parser("resources")
    res.add_argument("command",choices=["status","scan","ingest","verify","evidence"])
    res.add_argument("target",nargs="?")
    res.add_argument("--kind",default="editor-pack-collection")
    res.add_argument("--no-analyze",action="store_true")
    res.add_argument("--accept",action="store_true")
    a=sub.add_parser("analyze")
    a.add_argument("source")
    a.add_argument("label",type=job_id)
    c=sub.add_parser("compare")
    c.add_argument("job",type=job_id)
    c.add_argument("versions",nargs=2,type=int)
    c.add_argument("--frames",nargs="+",type=int,required=True)
    cat=sub.add_parser("catalog")
    cat.add_argument("query",nargs="?",default="")
    cat.add_argument("--version",type=int,default=2)
    p=sub.add_parser("plan")
    p.add_argument("job",type=job_id)
    p.add_argument("shots",nargs="+",type=job_id)
    p.add_argument("--music",required=True,type=job_id)
    p.add_argument("--seconds",type=float,required=True)
    p.add_argument("--width",type=int,default=1920)
    p.add_argument("--height",type=int,default=1080)
    p.add_argument("--fps",type=int,default=30)
    p.add_argument("--lyrics",nargs="*",default=None)
    p.add_argument("--direction",choices=MODES)
    p.add_argument("--xml")
    p.add_argument("--presets",nargs="*",default=None,
                   help="Explicit preset per lyric phrase; overrides scene-driven auto selection")
    for name in ["validate","render","preview","import-xml"]:
        r=sub.add_parser(name)
        r.add_argument("job",type=job_id)
        r.add_argument("file")
        if name=="import-xml": r.add_argument("xml")
    im=sub.add_parser("inspect-media")
    im.add_argument("source")
    im.add_argument("out")
    im.add_argument("--ocr-every",type=int,default=0,help="OCR sample stride; 0 disables OCR")
    mq=sub.add_parser("media-query")
    mq.add_argument("out")
    mq.add_argument("--at",type=float)
    mq.add_argument("--window",type=float,default=1.0)
    mq.add_argument("--search")
    mq.add_argument("--kind")
    mq.add_argument("--cuts",action="store_true")
    f=sub.add_parser("feedback")
    f.add_argument("job",type=job_id)
    f.add_argument("key",choices=["style","shutter","shot_seconds","grade","look","direction","title"])
    f.add_argument("value")
    f.add_argument("--reference",required=True)
    f.add_argument("--note",required=True)
    f.add_argument("--studio",action="store_true")
    args=parser.parse_args()
    if args.action=="timeline-migrate":
        import timeline
        plan=read(args.file)
        ir=timeline.migrate(plan)
        print(json.dumps(ir,ensure_ascii=False,indent=2,default=str))
        return
    if args.action=="timeline-diff":
        import timeline
        a=timeline.migrate(read(args.left)); b=timeline.migrate(read(args.right))
        print(json.dumps(timeline.diff(a,b),ensure_ascii=False,indent=2))
        return
    if args.action=="doctor":
        import diagnostics, json as _json
        print(_json.dumps(diagnostics.doctor(),indent=2,default=str))
        return
    if args.action=="benchmark":
        import diagnostics, json as _json
        print(_json.dumps(diagnostics.benchmark(),indent=2,default=str))
        return
    if args.action=="resources":
        import registry
        fn={"status":registry.status,"scan":registry.scan,
            "ingest":lambda:registry.ingest(args.target,kind=args.kind,analyze=not args.no_analyze),
            "verify":lambda:registry.verify(args.target,accept=getattr(args,"accept",False)),
            "evidence":lambda:registry.evidence(args.target)}[args.command]
        out=fn()
        if isinstance(out,list):
            for row in out:
                if isinstance(row,dict) and "stages" in row:
                    print(f"{row.get('id','?'):24s} {row.get('kind',''):22s} files={row.get('files','')} renders={row.get('renders',0)} stages={'/'.join(row['stages'])}")
                elif isinstance(row,dict):
                    print(row.get("id",row.get("path")),row)
                else: print(row)
        else: print(json.dumps(out,ensure_ascii=False,default=str,indent=2))
        return
    if args.action=="inspect-media":
        import insight
        index=insight.build(args.source,ROOT/args.out,ocr_every=args.ocr_every)
        print(json.dumps(index,ensure_ascii=False,indent=2))
        return
    if args.action=="media-query":
        import insight
        if args.cuts:
            out=insight.cut_candidates(ROOT/args.out)
        else:
            out=insight.query(ROOT/args.out,at=args.at,window=args.window,
                              search=args.search,kind=args.kind)
        print(json.dumps(out,ensure_ascii=False,indent=2))
        return
    if args.action=="inspect-packs":
        from packs import inspect
        return inspect(args.source,ROOT/"downloads/staging"/args.label)
    if args.action=="compare":
        from review import compare
        return compare(args.job,args.versions,args.frames)
    if args.action=="catalog":
        catalog=read(ROOT/"library"/f"v{args.version:03}"/"manifest.json")
        for item in catalog["items"]:
            if args.query.casefold() in (item["category"]+" "+item["name"]).casefold():
                print(item["category"],item["name"],item["compatibility"],
                      json.dumps(item["parameters"],ensure_ascii=True) if args.query else "")
        return
    if args.action=="feedback":
        return feedback(args)
    if args.action=="analyze":
        from perception import analyze
        return analyze(args.source,ROOT/"previews"/args.label)
    from render import validate,render
    if args.action=="plan":
        from edit import propose
        from typography import build_beat_synced_lyrics, scene_context
        docs=[read(ROOT/"previews"/label/"shots.json") for label in args.shots]
        music=read(ROOT/"previews"/args.music/"music.json")
        prefs=preferences(args.job)
        mode=args.direction or prefs.get("direction")
        if mode:
            prefs.setdefault("shot_seconds",MODES[mode][0])
        plan=propose(docs,music,args.seconds,args.fps,args.width,args.height,prefs)
        if mode:
            direct(plan,music,mode,prefs)
        elif prefs.get("look"):
            from copy import deepcopy
            for clip in plan["clips"]:
                clip["look"]=prefs["look"]
                clip["color"]=deepcopy(LOOKS[prefs["look"]])
                clip["grade"]=prefs.get("grade",0)
        if args.lyrics:
            default_style=plan["clips"][0]["style"] if plan["clips"] else "Night Neon"
            # Warmth comes from the selected shots; it steers warm/cool preset choice.
            warmth=sum(s.get("warmth",0.0) for doc in docs for s in doc["shots"])/max(
                1,sum(1 for doc in docs for s in doc["shots"]))
            ctx=scene_context(plan["clips"],music,warmth=warmth)
            ctx["style"]=default_style
            plan["typography_context"]=ctx
            plan["titles"]=build_beat_synced_lyrics(
                args.lyrics, plan["beat_frames"], args.fps, plan["frames"], default_style,
                context=ctx, presets=args.presets or ([prefs["title"]] if "title" in prefs else None)
            )
    else:
        plan=read(args.file)
    if args.action in ("plan","import-xml"):
        if args.xml:
            from alight import import_scene
            print(import_scene(args.xml,plan))
        validate(plan)
        base=ROOT/"projects"/args.job
        base.mkdir(parents=True,exist_ok=True)
        number=1
        while (base/f"proposal_{number:03}.json").exists():
            number+=1
        path=base/f"proposal_{number:03}.json"
        save(path,plan)
        print(path)
        return
    if args.action=="validate":
        print(f"{len(validate(plan))} segments, {plan['frames']} frames")
    else:
        if args.action=="preview":
            factor=min(1,960/max(plan["width"],plan["height"]))
            for k in ("width","height"):
                plan[k]=max(64,2*round(plan[k]*factor/2))
            plan["preview"]=True
        render(plan,args.job)


if __name__=="__main__":
    main()
