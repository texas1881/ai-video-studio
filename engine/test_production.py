import unittest
import tempfile
from unittest.mock import patch
import json
from pathlib import Path
import cv2 as cv
import numpy as np
import alight, color, fx, prism
import fixtures
from common import ROOT, read, digest
from director import LOOKS,sfx
from edit import time_map,bezier
from render import flash_review,validate
from typography import validate_title,eval_curve

SCENE = b"""<scene width="1080" height="1920" fps="30" totalTime="3100">
<text id="1" startTime="200" endTime="3100" size="157"><content>TEST</content>
<transform><opacity><kf t="0" v="0" e="cubicBezier 0.2 0.6 0.4 1"/>
<kf t="0.21" v="1"/><kf t="0.80" v="1"/><kf t="1" v="0"/></opacity>
<scale><kf t="0" v="1.13"/><kf t="1" v="1"/></scale></transform></text></scene>"""


class Production(unittest.TestCase):
    def test_asymmetric_lut(self):
        with tempfile.TemporaryDirectory() as work:
            p=Path(work)/"tiny.cube"
            p.write_text("LUT_3D_SIZE 2\n"+"".join(f"{r} {g} {b*.3}\n" for b in range(2)
                         for g in range(2) for r in range(2)))
            n,t=color._cube(p)
            sample=np.array([[[.8,.4,.1]]],np.float32)
            np.testing.assert_allclose(color.sample_lut(sample,t,n),[[[.24,.4,.1]]],atol=1e-6)
            p.write_text("DOMAIN_MIN -1 0 0\n"+p.read_text())
            with self.assertRaisesRegex(ValueError,"domain"): color._cube(p)
            p=p.with_suffix(".3dl")
            p.write_text("2\n"+"".join(f"{r} {g} {b}\n" for r in (0,1023)
                         for g in (0,1023) for b in (0,1023)))
            n,t=color._3dl(p)
            np.testing.assert_allclose(color.sample_lut(sample,t,n),sample,atol=1e-6)

    def test_cdl_and_skin(self):
        sample=np.full((21,45,3),(.35,.5,.74),np.float32)
        spec=color._cdl_from({"slope":["0.5","1","1"]})
        np.testing.assert_allclose(color.apply_cdl(sample,spec)[0,0],[.35,.5,.37],atol=1e-6)
        protected=color.protect_skin(sample,sample[:,:,::-1],1)
        self.assertGreater(protected[10,22,2],protected[10,22,0])
        with tempfile.TemporaryDirectory() as work:
            p=Path(work)/"unsafe.cdl"
            p.write_text("<!DOCTYPE a><a><Slope>1 1 1</Slope></a>")
            with self.assertRaises(ValueError): color._look(p)

    def test_looks(self):
        a=np.random.default_rng(3).integers(0,255,(37,83,3),np.uint8)
        for look in LOOKS.values():
            if look.get("lut") and not (ROOT/look["lut"]).exists():
                look={k:v for k,v in look.items() if k!="lut"}
            color.validate_color({"color":look})
            b=color.apply_uint8(a,look)
            self.assertEqual(a.shape,b.shape)
            self.assertGreater(cv.norm(a,b,cv.NORM_L1),0)
        with self.assertRaises(ValueError): color.load("../outside.cube")

    def test_scene(self):
        plan={"frames":120,"fps":30}
        doc=SCENE
        info=alight.parse(doc,plan)
        t=validate_title(plan["titles"][0],120)
        self.assertEqual((t["start"],t["end"]),(6,93))
        self.assertGreater(eval_curve(t["curves"]["opacity"],.105),.7)
        self.assertFalse(info["unsupported"])
        p={"frames":120,"fps":30}
        other=doc.replace(b"</text>",b'<effect id="unknown"/></text>')
        self.assertIn(["1","effect","unknown"],alight.parse(other,p)["unsupported"])

    def test_reject_active_xml(self):
        for xml in [b'<!DOCTYPE scene><scene/>',b'<scene><script/></scene>',
                    b'<scene>'+b'<g>'*20+b'</g>'*20+b'</scene>',b'A'*1048577,
                    b'<scene width="NaN" height="1"/>',b'\0<scene/>']:
            with self.assertRaises(ValueError): alight.parse(xml,{"fps":30})
        source=SCENE
        for bad in (source.replace(b't="0.80"',b't="0.01"'),
                    source.replace(b'</text>',b'<effect id="customShader"/></text>'),
                    source.replace(b'</scene>',b'<text id="2"><content>B</content><script/></text></scene>'),
                    source.replace(b'v="1.13"',b'v="NaN"')):
            p={"frames":120,"fps":30}
            with self.assertRaises(ValueError): alight.parse(bad,p)
            self.assertNotIn("titles",p)

    def test_inert_media(self):
        plan={"frames":120,"fps":30}
        report=alight.parse(b'<scene width="64" height="64"><video id="7" src="https://invalid.invalid/file"><effect id="ignored"><property name="amount"/></effect></video></scene>',plan)
        self.assertFalse(plan["titles"])
        self.assertEqual(report["layers"][0]["properties"][0]["name"],"amount")
        self.assertNotIn("invalid.invalid",str(report))

    def test_decode_retime(self):
        from picture import frames
        from common import asset
        plan=fixtures.lab_plan(ROOT/"engine/lab.json")
        c=plan["clips"][0].copy()
        rate=validate(plan)[0][-1]
        c.update(source_in=0,source_out=16/rate,shutter=0,interpolation="nearest",grade=0)
        def decode(**kw):
            clip={**c,**kw}
            return list(frames(asset(c["source"]),clip,112,64,rate,time_map(16,{"freeze":kw["freeze"]} if "freeze" in kw else {}),{}))
        normal=decode()
        rev=decode(reverse=True)
        self.assertFalse(np.array_equal(normal[0],normal[-1]))
        for x,y in zip(normal,rev[::-1]): np.testing.assert_array_equal(x,y)
        held=decode(freeze=[5,9])
        np.testing.assert_array_equal(held[5],held[8])
        stutter=decode(stutter=3)
        np.testing.assert_array_equal(stutter[0],stutter[2])

    def test_velocity(self):
        keys=[[0,1,[.15,0,.3,1]],[.6,2,[.25,.1,.5,1]],[1,.4]]
        clock=time_map(90,dict(speed_bezier=keys,freeze=[30,40]))
        self.assertAlmostEqual(clock[-1],1)
        np.testing.assert_array_equal(np.flatnonzero(np.diff(clock)==0),np.arange(30,40))
        self.assertAlmostEqual(float(bezier(.5,[.1,0,.9,1])),.5,places=5)

    def test_transitions_and_overlays(self):
        a=np.random.default_rng(14).integers(0,255,(112,168,3),np.uint8)
        old=a.copy()
        b=255-a
        for kind in fx.NEW_KINDS:
            for k,target in [(0,a),(1,b)]:
                np.testing.assert_array_equal(fx.transition(a,b,k,kind),target)
            self.assertEqual(fx.transition(a,b,.4,kind).shape,a.shape)
        for kind in fx.OVERLAY_KINDS:
            plan={"frames":40,"fx":{"overlays":[dict(kind=kind,amount=.6,start=2,end=12)]}}
            np.testing.assert_array_equal(fx.overlay(a,plan,12,30),a)
            self.assertEqual(fx.overlay(a,plan,6,30).shape,a.shape)
            np.testing.assert_array_equal(a,old)

    def test_flash_guard(self):
        self.assertEqual(flash_review([30,160]*4,30),4)
        for pulses in ([11,52,13],[2,2],[20,28]):
            with self.assertRaises(ValueError):
                fx.validate_fx({"frames":90,"fps":30,"fx":{"impacts":[dict(kind="flash",frame=f) for f in pulses]}})

    def test_synthetic_sfx_clock(self):
        with tempfile.TemporaryDirectory() as work, patch("director.ROOT",Path(work)):
            folder=Path(work)/"assets/sfx"
            folder.mkdir(parents=True)
            source=folder/"probe.wav"
            source.write_bytes(b"sync-marker")
            (folder/"sounds.json").write_text(json.dumps({"sounds":[
                {"id":"probe","sha256":digest(source),"sync":{"at":1.978}}]}))
            stem=sfx("probe",12,30,-9)
            self.assertAlmostEqual(stem["at"]+1.978-stem["in"],.4)
            source.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"fingerprint"):
                sfx("probe",12,30,-9)

    @unittest.skipUnless((ROOT/"assets/sfx/riser-2s-strong.wav").is_file(),"local SFX")
    def test_sfx_clock(self):
        stem=sfx("riser-2s-strong",12,30,-9)
        self.assertAlmostEqual(stem["at"]+1.978-stem["in"],.4)
        self.assertEqual(digest(ROOT/stem["source"]),stem["sha256"])

    def test_prism(self):
        a=np.zeros((54,96,3),np.uint8)
        a[:,48,:]=255
        out=prism.apply(a,.65)
        self.assertLessEqual(cv.norm(out,prism.cpu(a,.65),cv.NORM_INF),1)
        self.assertGreater(out[0,49,0],100)
        self.assertGreater(out[0,47,2],100)


if __name__=="__main__":
    unittest.main()
