import copy,hashlib,tempfile,unittest
from pathlib import Path
from verify_review import check_browser_evidence


class BrowserEvidenceTests(unittest.TestCase):
    def fixture(self,folder):
        report={'status':'PASS_SYNTHETIC_BROWSER_ONLY','source_hashes':{}}
        for name in ('software/visual/evidence.js','software/visual/index.html','software/visual_app.py',
                     'software/visual/browser_checks/evidence_setup.js','software/visual/browser_checks/evidence_checks.js'):
            path=folder/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'fixture')
            report['source_hashes'][name]=hashlib.sha256(path.read_bytes()).hexdigest()
        for key in ('physical_camera_opened','camera_commissioned','synchronized_sampling','diagnostic_authority',
                    'hardware_qualified','fabrication_released','energized_operation_authorized'):report[key]=False
        return report
    def test_matching_source_evidence_never_grants_physical_qualification(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);report=self.fixture(root)
            self.assertEqual(check_browser_evidence(root,report),'VERIFIED_SYNTHETIC_BROWSER_EVIDENCE_INTEGRITY_ONLY')
    def test_changed_source_or_incomplete_coverage_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);report=self.fixture(root)
            missing=copy.deepcopy(report);missing['source_hashes'].pop('software/visual_app.py')
            with self.assertRaises(ValueError):check_browser_evidence(root,missing)
            (root/'software/visual/evidence.js').write_bytes(b'changed')
            with self.assertRaises(ValueError):check_browser_evidence(root,report)
    def test_simulated_checks_cannot_be_relabelled_as_hardware_or_synchronized(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);report=self.fixture(root)
            for key in ('camera_commissioned','synchronized_sampling','diagnostic_authority','hardware_qualified'):
                changed=copy.deepcopy(report);changed[key]=True
                with self.assertRaises(ValueError):check_browser_evidence(root,changed)


if __name__=='__main__':unittest.main()
