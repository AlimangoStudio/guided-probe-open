import dataclasses
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest
from workstation import (Capabilities, OpenOscDmm, Point, ProbePlan, Reading,
                         Rejected, StableWindow, admit, demo, overlay_svg,
                         record_measurement)


def plan(mode="VOLT:DC", simulated=False):
    unit = "OHM" if mode == "RES" else "V"
    return ProbePlan("fixture/rail", "a"*64, Point(.2,.3,"reference",True),
                     Point(.7,.8,"reference",True), mode, 0, 30, unit, simulated)


class FoundationTests(unittest.TestCase):
    def test_unverified_probe_rejected(self):
        p = plan()
        with self.assertRaises(Rejected):
            dataclasses.replace(p, red=Point(.1,.2,"",False)).validate()

    def test_nan_coordinates_and_expectations_rejected(self):
        for p in (dataclasses.replace(plan(), red=Point(float("nan"),.1,"e",True)),
                  dataclasses.replace(plan(), expected_max=float("inf"))):
            with self.assertRaises(Rejected): p.validate()

    def test_missing_isolation_rejected(self):
        with self.assertRaises(Rejected):
            admit(plan(), Capabilities("x",frozenset({"VOLT:DC"})),None,1)

    def test_energized_stale_wrong_target_contact_nan_cannot_enable_ohms(self):
        p = plan("RES")
        caps = Capabilities("x",frozenset({"RES"}),True,True)
        good = Reading(1,p.target,"VOLT:DC",.001,"V",1,contact="VERIFIED")
        self.assertTrue(admit(p,caps,good,1))
        for bad in (None, dataclasses.replace(good,value=21),
                    dataclasses.replace(good,timestamp=0),
                    dataclasses.replace(good,target="other"),
                    dataclasses.replace(good,contact="UNKNOWN"),
                    dataclasses.replace(good,value=float("nan")),
                    dataclasses.replace(good,simulated=True)):
            with self.subTest(bad=bad), self.assertRaises(Rejected): admit(p,caps,bad,1)

    def test_hardware_interlock_qualification_required(self):
        with self.assertRaises(Rejected):
            admit(plan("RES"),Capabilities("x",frozenset({"RES"}),True),None,1)

    def test_stable_reading_accepted_only_after_dwell(self):
        window = StableWindow("a","VOLT:DC")
        for i in range(5):
            result = window.push(Reading(i,"a","VOLT:DC",21,"V",i*.1,contact="VERIFIED"),i*.1)
            self.assertEqual(result,21 if i==4 else None)

    def test_invalid_reading_breaks_stability(self):
        base = Reading(9,"a","VOLT:DC",21,"V",.3,contact="VERIFIED")
        for bad in (dataclasses.replace(base,contact="UNKNOWN"),
                    dataclasses.replace(base,value=float("nan")),
                    dataclasses.replace(base,status="OVERLOAD"),
                    dataclasses.replace(base,unit="A"),
                    dataclasses.replace(base,target="wrong"),
                    dataclasses.replace(base,timestamp=-1),
                    dataclasses.replace(base,simulated=True)):
            with self.subTest(bad=bad):
                w=StableWindow("a","VOLT:DC")
                for i in range(3): w.push(dataclasses.replace(base,seq=i,timestamp=i*.1),i*.1)
                self.assertIsNone(w.push(bad,.3))
                self.assertEqual(len(w.samples),0)

    def test_duplicate_or_reordered_sequence_not_accepted(self):
        w=StableWindow("a","VOLT:DC")
        w.push(Reading(5,"a","VOLT:DC",1,"V",.1,contact="VERIFIED"),.1)
        self.assertIsNone(w.push(Reading(5,"a","VOLT:DC",1,"V",.2,contact="VERIFIED"),.2))
        self.assertEqual(len(w.samples),0)

    def test_unstable_and_gap_not_accepted(self):
        w=StableWindow("a","VOLT:DC")
        for i in range(6):
            self.assertIsNone(w.push(Reading(i,"a","VOLT:DC",i,"V",i*.1,contact="VERIFIED"),i*.1))
        w.push(Reading(9,"a","VOLT:DC",2,"V",2,contact="VERIFIED"),2)
        self.assertEqual(len(w.samples),1)

    def test_openosc_requires_fresh_read_and_rejects_bad_reply(self):
        class Fake:
            def __init__(self): self.calls=[]; self.reply="21.0"
            def write(self,c): self.calls.append(c)
            def query(self,c):
                self.calls.append(c)
                return {"*IDN?":"OPENOSC,TEST", "*OPC?":"1"}.get(c,self.reply)
        t=Fake(); m=OpenOscDmm(t,isolation_qualified=True); m.configure("VOLT:DC")
        self.assertEqual(m.read("a",1).contact,"UNKNOWN")
        self.assertEqual(t.calls[-1],"DMM:READ?")
        for reply in ("nan","inf","31","OVLD","-31"):
            t.reply=reply
            with self.assertRaises(Rejected): m.read("a",1)
        with self.assertRaises(Rejected): m.configure("RES")

    def test_overlay_uses_original_and_rejects_hash_or_dimensions(self):
        with tempfile.TemporaryDirectory() as d:
            # Valid PNG fixture generated without any PCB photograph.
            import zlib
            def chunk(kind,data):
                return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data))
            image=(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,2,0,0,0))+
                   chunk(b"IDAT",zlib.compress(b"\x00\xff\xff\xff"))+chunk(b"IEND",b""))
            f=Path(d)/"original.png"; f.write_bytes(image)
            p=dataclasses.replace(plan(),photo_sha256=hashlib.sha256(image).hexdigest())
            before=f.read_bytes(); svg=overlay_svg(f,p,1,1)
            self.assertIn("data:image/png;base64,",svg); self.assertEqual(f.read_bytes(),before)
            with self.assertRaises(Rejected): overlay_svg(f,p,2,1)
            with self.assertRaises(Rejected): overlay_svg(f,plan(),1,1)

    def test_simulation_never_claims_real_diagnosis(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"readings.jsonl"; entry=demo(f)
            self.assertEqual(entry["verification"],"SIMULATED")
            self.assertIsNone(entry["diagnosis"])
            self.assertEqual(len(f.read_text().splitlines()),1)
            self.assertTrue(all(r["simulated"] for r in json.loads(f.read_text())["readings"]))

    def test_record_rejects_mismatched_units_and_targets(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(Rejected):
                record_measurement(Path(d)/"x",plan(),[Reading(1,"wrong","VOLT:DC",1,"V",1)],1)


if __name__ == "__main__": unittest.main(verbosity=2)
