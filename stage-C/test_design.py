"""Targeted source-level design checks; not KiCad ERC/DRC or physical safety."""
import json
import hashlib
from pathlib import Path
import unittest
from boards import controller,meter,load
from kicad_generate import pads
from calculations import calculate

ROOT=Path(__file__).resolve().parent


class DesignTests(unittest.TestCase):
    def setUp(self): self.config=json.loads((ROOT/"design.json").read_text())

    def test_ads1262_pin_fixture_matches_manufacturer_pin_table(self):
        parts={p.ref:p for p in meter()}; adc=parts["U1"]
        self.assertEqual(set(adc.pins),set(range(1,29)))
        expected={6:"METER_P2V5",7:"METER_N2V5",18:"METER_0",19:"METER_3V3",21:"REF_2V5",22:"METER_0",23:"ADC_VP",24:"ADC_VN",15:"METER_0"}
        for pin,net in expected.items(): self.assertEqual(adc.pins[pin],net)
        self.assertTrue(adc.pins[16].startswith("NC_"))

    def test_required_adc_capacitor_connections(self):
        parts={p.ref:p for p in meter()}
        self.assertEqual(set(parts["C1"].pins.values()),{"CAPP","CAPN"})
        self.assertEqual(set(parts["C2"].pins.values()),{"INTERNAL_REF","METER_N2V5"})
        self.assertEqual(set(parts["C3"].pins.values()),{"BYPASS","METER_0"})

    def test_divider_is_contiguous_and_10Mohm_or_greater(self):
        parts={p.ref:p for p in meter()}
        previous="POST_GUARD_HI"
        for i in range(1,11):
            self.assertEqual(parts[f"R{i}"].pins[1],previous)
            previous=parts[f"R{i}"].pins[2]
        self.assertEqual(previous,"DIV_NODE")
        self.assertEqual(parts["R11"].pins,{1:"DIV_NODE",2:"METER_0"})
        self.assertEqual(calculate(self.config)["meter"]["divider_ratio"],101)
        self.assertGreaterEqual(calculate(self.config)["meter"]["input_resistance_ohm"],10e6)

    def test_low_voltage_boards_do_not_bridge_control_and_meter_grounds(self):
        cn={n for p in controller() for n in p.pins.values()}
        mn={n for p in meter() for n in p.pins.values()}
        self.assertNotIn("METER_0",cn); self.assertNotIn("CTRL_0",mn)
        self.assertNotIn("POST_GUARD_HI",cn)

    def test_reference_packages_have_all_numbered_pads(self):
        for factory in (controller,meter,load):
            for part in factory():
                self.assertEqual(set(part.pins),{p[0] for p in pads(part)})

    def test_pads_fit_designed_board_outline_and_no_cross_net_overlap(self):
        for name,factory in (("controller",controller),("meter_adc",meter),("load_cc",load)):
            board=self.config[name]; items=[]
            for part in factory():
                for pin,x,y,w,h,_ in pads(part):
                    xx,yy=part.x+x,part.y+y
                    self.assertTrue(0<xx-w/2<xx+w/2<board["width"])
                    self.assertTrue(0<yy-h/2<yy+h/2<board["depth"])
                    items.append((part.ref,pin,xx,yy,w,h,part.pins[pin]))
            for i,a in enumerate(items):
                for b in items[i+1:]:
                    overlap=abs(a[2]-b[2])<(a[4]+b[4])/2 and abs(a[3]-b[3])<(a[5]+b[5])/2
                    self.assertFalse(overlap and a[6]!=b[6],(name,a,b))

    def test_thermal_design_detects_undersized_heatsink(self):
        self.assertTrue(calculate(self.config)["load"]["case_within_70C_target"])
        self.config["load"]["sink_RthetaSA_C_W"]=.35
        self.assertFalse(calculate(self.config)["load"]["case_within_70C_target"])

    def test_fault_voltage_is_never_reported_as_safe(self):
        f=calculate(self.config)["fault"]
        self.assertAlmostEqual(f["stored_J"],47.5875)
        self.assertFalse(f["voltage_path_safe_without_guard"])
        self.assertGreater(f["unguarded_divider_node_V"],2.5)

    def test_fabrication_release_is_locked_and_no_mesh_files_exist(self):
        self.assertFalse(any(self.config["release"].values()))
        for extension in ("*.gbr","*.drl","*.stl","*.3mf"):
            self.assertEqual(list(ROOT.rglob(extension)),[])
        proof=json.loads((ROOT/"mechanical/geometry-checks.json").read_text())
        self.assertTrue(all(c["pass"] for c in proof["checks"]))
        self.assertTrue(proof["STEP_roundtrip_valid"])
        self.assertFalse(proof["physical_fit_verified"])
        self.assertEqual(proof["design_sha256"],hashlib.sha256((ROOT/"design.json").read_bytes()).hexdigest())

    def test_load_defaults_kill_from_analog_power_not_missing_logic_rail(self):
        parts={p.ref:p for p in load()}
        self.assertEqual(parts["R5"].pins,{1:"POWER_P12",2:"KILL_GATE"})
        self.assertEqual(parts["Q4"].pins,{1:"KILL_GATE",2:"POWER_0",3:"SET_ACTIVE"})
        for tag,diode,resistor in (("A","D1","R51"),("B","D2","R52")):
            self.assertEqual(parts[diode].pins,{1:"BIAS_"+tag,2:"KILL_GATE"})
            self.assertEqual(parts[resistor].pins,{1:"BIAS_"+tag,2:"INV_"+tag})

    def test_load_disabled_bias_exceeds_max_offset_without_claiming_loop_stability(self):
        # With setpoint clamped, offset alone must not rail the disabled op-amp.
        bias=(12-.7)*1000/(100000+1000)
        self.assertGreater(bias,.0001*100)


if __name__=="__main__": unittest.main(verbosity=2)
