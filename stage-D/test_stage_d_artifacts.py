from pathlib import Path
import unittest,json,hashlib,struct,zipfile,xml.etree.ElementTree as ET
from protection_calculations import calculate
ROOT=Path(__file__).resolve().parent

class StageDArtifactTests(unittest.TestCase):
    def test_fit_release_is_separate_from_energized_gates(self):
        r=json.loads((ROOT/'unpowered-fit/RELEASE.json').read_text())
        self.assertTrue(r['owner_authorized']);self.assertFalse(r['energized_operation_authorized'])
        self.assertFalse(r['electrical_fabrication_authorized']);self.assertEqual(len(r['parts']),25)
        for stage in ('stage-C','stage-D'):
            self.assertFalse(any(json.loads((ROOT.parent/stage/'design.json').read_text())['release'].values()))
        self.assertEqual(r['source_design_sha256'],hashlib.sha256((ROOT.parent/'stage-C/design.json').read_bytes()).hexdigest())
    def test_actual_mesh_files_match_manifest_and_contain_triangles(self):
        r=json.loads((ROOT/'unpowered-fit/RELEASE.json').read_text())
        for part in r['parts']:
            for row in part['files']:
                path=ROOT/'unpowered-fit'/row['file'];data=path.read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(),row['sha256'])
                if path.suffix=='.stl':
                    count=struct.unpack('<I',data[80:84])[0];self.assertGreater(count,0);self.assertEqual(len(data),84+50*count)
                else:
                    with zipfile.ZipFile(path) as z:
                        model=ET.fromstring(z.read('3D/3dmodel.model'))
                        self.assertGreater(len(model.findall('.//{*}triangle')),0)
    def test_native_reports_do_not_hide_drc_failures(self):
        rows=json.loads((ROOT/'native-checks/summary.json').read_text())
        self.assertEqual(len(rows),8)
        self.assertTrue(all(row['exit_code']==0 for row in rows if row['check']=='erc'))
        for row in rows:
            if row['unconnected']>0:self.assertNotEqual(row['exit_code'],0)
            self.assertEqual(row['schematic_parity_violations'],0)
        self.assertTrue(all(row['fabrication_released'] is False for row in rows))
    def test_signal_isolator_has_no_conductive_cross_domain_net(self):
        rows=json.loads((ROOT/'electronics/isolation_signal/connectivity.json').read_text())
        byref={row['ref']:row for row in rows}
        for ref in ('U1','U2'):
            p=byref[ref]['pins']
            self.assertEqual(p['1'],'CTRL_3V3');self.assertEqual(p['16'],'METER_3V3')
            self.assertEqual(p['2'],'CTRL_0');self.assertEqual(p['15'],'METER_0')
            self.assertFalse(set(p[str(i)] for i in range(1,9)) & set(p[str(i)] for i in range(9,17)))
    def test_fault_and_airflow_are_not_survival_or_fan_qualification(self):
        d=calculate();self.assertAlmostEqual(d['fault']['stored_energy_J'],47.5875)
        self.assertGreater(d['cooling']['ideal_airflow_CFM'],14)
        self.assertFalse(any(d['release'].values()))

if __name__=='__main__':unittest.main()
