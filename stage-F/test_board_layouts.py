"""Targeted native-board checks; run with KiCad's Python, not the full suite."""
from pathlib import Path
import hashlib
import json
import math
import unittest
import pcbnew
from route_hmi import HmiRouter, grid

ROOT=Path(__file__).resolve().parent


class BoardLayoutTests(unittest.TestCase):
    def test_same_net_vias_still_need_manufacturing_hole_spacing(self):
        router=HmiRouter(pcbnew.BOARD(),80,70)
        router.holes.append((10,10,.15))
        # Two 0.3-mm drills 0.5 mm apart leave only 0.2 mm between holes.
        self.assertFalse(router.via_free((round(10/grid.GRID),round(10.5/grid.GRID),0),1))
        self.assertTrue(router.via_free((round(10/grid.GRID),round(11/grid.GRID),0),1))

    def test_hmi_has_clean_current_native_checks_and_unchanged_schematic(self):
        name='hmi_interface'
        folder=ROOT/'electronics'/name
        rows=json.loads((ROOT/'native-checks'/name/'summary.json').read_text())
        for row in rows:
            suffix='kicad_sch' if row['check']=='erc' else 'kicad_pcb'
            self.assertEqual(hashlib.sha256((folder/(name+'.'+suffix)).read_bytes()).hexdigest(),row['input_sha256'])
            self.assertEqual(row['exit_code'],0)
            self.assertFalse(row['violations'])
            self.assertEqual(row['unconnected_items'],0)
            self.assertEqual(row['parity_violations'],0)
            self.assertFalse(row['fabrication_released'])
        self.assertEqual((folder/(name+'.kicad_sch')).read_bytes(),
                         (ROOT.parent/'stage-E/electronics'/name/(name+'.kicad_sch')).read_bytes())

    def test_adc_candidate_has_dedicated_ground_and_short_local_bypass_placement(self):
        folder=ROOT/'electronics/meter_adc_four_layer'
        path=folder/'meter_adc_four_layer.kicad_pcb'
        review=json.loads((folder/'placement-review.json').read_text())
        self.assertEqual(review['input_sha256'],hashlib.sha256(path.read_bytes()).hexdigest())
        board=pcbnew.LoadBoard(str(path))
        self.assertEqual(board.GetCopperLayerCount(),4)
        self.assertTrue(any(z.GetLayer()==pcbnew.In1_Cu and z.GetNetname()=='/METER_0' for z in board.Zones()))
        self.assertFalse(any(t.GetLayer()==pcbnew.In1_Cu for t in board.GetTracks() if not isinstance(t,pcbnew.PCB_VIA)))
        fps={f.GetReference():f for f in board.GetFootprints()}
        for pin,ref in (('6','C4'),('19','C6'),('17','C3')):
            a=next(p for p in fps['U1'].Pads() if p.GetNumber()==pin)
            b=next(p for p in fps[ref].Pads() if p.GetNumber()=='1')
            self.assertEqual(a.GetNetCode(),b.GetNetCode())
            self.assertLessEqual(math.hypot(pcbnew.ToMM(a.GetPosition().x-b.GetPosition().x),
                                            pcbnew.ToMM(a.GetPosition().y-b.GetPosition().y)),2.5)
        self.assertFalse(review['fabrication_released'])
        drc=json.loads((ROOT/'native-checks/meter_adc_four_layer/summary.json').read_text())[1]
        self.assertFalse(drc['violations'])
        self.assertEqual(drc['unconnected_items'],0)
        self.assertEqual(drc['exit_code'],0)


if __name__=='__main__':
    unittest.main()
