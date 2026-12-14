"""Native geometry/integration regressions, not electrical qualification."""
from pathlib import Path
import hashlib,json,unittest,math
import pcbnew
ROOT=Path(__file__).resolve().parent


class LoadPowerLayoutTests(unittest.TestCase):
    def setUp(self):
        self.board=pcbnew.LoadBoard(str(ROOT/'electronics/load_cc/load_cc.kicad_pcb'))
        self.fps={f.GetReference():f for f in self.board.GetFootprints()}

    def test_power_terminal_has_manufacturer_five_mm_pitch_and_finished_holes(self):
        pads=sorted(self.fps['J1'].Pads(),key=lambda p:p.GetNumber())
        self.assertAlmostEqual(pcbnew.ToMM((pads[1].GetPosition()-pads[0].GetPosition()).EuclideanNorm()),5,places=4)
        self.assertTrue(all(abs(pcbnew.ToMM(p.GetDrillSize().x)-1.3)<1e-6 for p in pads))

    def test_kelvin_shunts_fit_the_selected_body_and_keep_sense_nodes_separate(self):
        for ref,tag in (('R11','A'),('R12','B')):
            fp=self.fps[ref];pads={p.GetNumber():p for p in fp.Pads()}
            self.assertIn('13FPR100E',fp.GetValue())
            self.assertAlmostEqual(abs(pcbnew.ToMM(pads['2'].GetPosition().x-pads['1'].GetPosition().x)),25.4,places=4)
            self.assertEqual(pads['3'].GetNetname(),'/SENSE_'+tag+'_P')
            self.assertEqual(pads['4'].GetNetname(),'/SENSE_'+tag+'_N')
            self.assertNotEqual(pads['1'].GetNetCode(),pads['3'].GetNetCode())
            self.assertNotEqual(pads['2'].GetNetCode(),pads['4'].GetNetCode())

    def test_to247_holes_accept_the_larger_lead_cross_section(self):
        for ref in ('Q1','Q2'):
            self.assertTrue(all(pcbnew.ToMM(p.GetDrillSize().x)>=1.8 for p in self.fps[ref].Pads()))

    def test_amplifier_bypass_caps_are_local_to_positive_supply(self):
        for amp,cap in (('U1','C3'),('U2','C4')):
            a=next(p for p in self.fps[amp].Pads() if p.GetNumber()=='5')
            c=next(p for p in self.fps[cap].Pads() if p.GetNumber()=='1')
            delta=a.GetPosition()-c.GetPosition()
            self.assertLessEqual(math.hypot(pcbnew.ToMM(delta.x),pcbnew.ToMM(delta.y)),2.5)

    def test_back_layer_power_widths_and_ground_planes_survive_signal_routing(self):
        tracks=[t for t in self.board.GetTracks() if not isinstance(t,pcbnew.PCB_VIA) and t.GetLayer()==pcbnew.B_Cu]
        for net,width in (('/LOAD_DRAIN',4),('/SHUNT_A',3),('/SHUNT_B',3)):
            power=[t for t in tracks if t.GetNetname()==net]
            self.assertTrue(power)
            self.assertTrue(all(pcbnew.ToMM(t.GetWidth())>=width for t in power))
        self.assertEqual({z.GetLayer() for z in self.board.Zones() if z.GetNetname()=='/POWER_0'},
                         {pcbnew.B_Cu,pcbnew.In1_Cu})
        self.assertIn('J4',self.fps)

    def test_load_and_monitor_native_checks_are_clean_current_and_not_released(self):
        for name in ('load_cc','load_monitor'):
            folder=ROOT/'electronics'/name
            for row in json.loads((ROOT/'native-checks'/name/'summary.json').read_text()):
                suffix='kicad_sch' if row['check']=='erc' else 'kicad_pcb'
                self.assertEqual(hashlib.sha256((folder/(name+'.'+suffix)).read_bytes()).hexdigest(),row['input_sha256'])
                self.assertEqual(row['exit_code'],0);self.assertFalse(row['violations'])
                self.assertEqual(row['unconnected_items'],0);self.assertEqual(row['parity_violations'],0)
                self.assertFalse(row['fabrication_released'])


if __name__=='__main__':unittest.main()
