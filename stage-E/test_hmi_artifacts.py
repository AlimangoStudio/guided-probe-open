import unittest,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent

class HmiArtifactTests(unittest.TestCase):
    def test_hmi_does_not_connect_to_dut_energy_or_stop_lines(self):
        rows=json.loads((ROOT/'electronics/hmi_interface/connectivity.json').read_text())
        nets={n for row in rows for n in row['pins'].values()}
        self.assertFalse(any(any(token in net for token in ('METER','POWER','SOURCE','LOAD','EXCITE','STOP','GUARD')) for net in nets))
        u=next(row for row in rows if row['ref']=='U1')['pins']
        self.assertEqual(u['9'],'CTRL_3V3');self.assertEqual(u['10'],'CTRL_0')
        self.assertEqual([u[str(i)] for i in range(21,27)],['ENC1_A','ENC1_B','ENC1_SW','ENC2_A','ENC2_B','ENC2_SW'])
        self.assertTrue(u['27'].startswith('NC_'));self.assertTrue(u['28'].startswith('NC_'))
    def test_native_evidence_and_mechanical_release_remain_truthful(self):
        rows=json.loads((ROOT/'native-checks/summary.json').read_text())
        for r in rows:
            suffix='kicad_sch' if r['check']=='erc' else 'kicad_pcb'
            p=ROOT/'electronics/hmi_interface'/('hmi_interface.'+suffix)
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),r['input_sha256'])
            self.assertEqual(r['parity_violations'],0);self.assertFalse(r['fabrication_released'])
            if r['check']=='erc':self.assertEqual(r['exit_code'],0)
            elif r['unconnected_items']>0:self.assertNotEqual(r['exit_code'],0)
        geometry=json.loads((ROOT/'mechanical/geometry-checks.json').read_text())
        self.assertTrue(geometry['valid']);self.assertFalse(geometry['energized_release']);self.assertFalse(geometry['STL_3MF_released'])

if __name__=='__main__':unittest.main()
