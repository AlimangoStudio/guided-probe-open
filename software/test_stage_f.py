from pathlib import Path
from dataclasses import replace
from io import BytesIO
import unittest,tempfile,json,hashlib
from PIL import Image
from visual_app import demo_session
from workstation import Rejected,overlay_svg
from photos import decode_original,store_original,raw_to_view
from case_workspace import CaseWorkspace

class StageFTests(unittest.TestCase):
    def session(self,path):
        s=demo_session(path);self.now=10.;s.clock=lambda:self.now;return s
    def tick(self,s,n=16):
        for _ in range(n):self.now+=.1;s.tick()
    def expert(self,s,action,**fields):
        return s.expert_request({'request_id':str(s.sequence.revision)+action,'expected_revision':s.control.revision,
          'expected_plan_revision':s.sequence.revision,'action':action,**fields})
    def jpeg(self,orientation=1):
        image=Image.new('RGB',(8,4),(20,80,140));image.putpixel((0,0),(220,30,20));exif=Image.Exif();exif[274]=orientation
        out=BytesIO();image.save(out,'JPEG',exif=exif);return out.getvalue()
    def test_all_jpeg_orientations_preserve_original_bytes_and_dimensions(self):
        with tempfile.TemporaryDirectory() as t:
            for orientation in range(1,9):
                data=self.jpeg(orientation);path,m=store_original(data,Path(t),'charger.jpg');v=decode_original(data)
                self.assertEqual(path.read_bytes(),data);self.assertEqual(m['original_sha256'],hashlib.sha256(data).hexdigest())
                self.assertEqual((v.width,v.height),(4,8) if orientation>=5 else (8,4))
                self.assertEqual(v.png[:8],b'\x89PNG\r\n\x1a\n')
    def test_jpeg_markers_bind_to_original_hash_and_oriented_view(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));data=self.jpeg(6);photo=Path(t)/'original.jpg';photo.write_bytes(data)
            plan=replace(s.steps[s.first].plan,photo_sha256=hashlib.sha256(data).hexdigest())
            svg=overlay_svg(photo,plan,4,8)
            self.assertIn('EXIF_ORIENTED_ORIGINAL_VIEW_NORMALIZED',svg);self.assertIn(plan.photo_sha256,svg)
            self.assertEqual(photo.read_bytes(),data);self.assertEqual(raw_to_view(.25,.75,6),(.25,.25))
            with self.assertRaises(Rejected):overlay_svg(photo,plan,8,4)
            photo.write_bytes(self.jpeg(1))
            with self.assertRaises(Rejected):overlay_svg(photo,plan,4,8)
    def test_invalid_photo_and_orientation_are_rejected(self):
        for data in (b'not a jpeg',self.jpeg(9)):
            with self.assertRaises(Rejected):decode_original(data)
    def test_import_new_original_cancels_acquisition_and_does_not_reuse_old_markers(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));s.start();s.import_photo(self.jpeg(6),'main-board.jpg')
            self.assertEqual(s.status,'PHOTO_REVIEW');self.assertNotIn('<circle',s.svg());self.assertIsNone(s.state()['expected'])
            with self.assertRaises(Rejected):s.start()
            self.assertFalse(self.expert(s,'PROCEED'));self.assertFalse(s.records.exists())
    def test_skip_never_creates_a_measurement_or_assumes_branch_pass(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));s.start();self.assertTrue(self.expert(s,'SKIP'))
            self.assertIn(s.first,s.sequence.skipped);self.assertNotIn(s.first,s.sequence.results)
            self.assertEqual(s.status,'EXPERT_REVIEW_REQUIRED');self.assertFalse(s.records.exists())
            self.assertFalse(self.expert(s,'PROCEED',step_id='repeat'))
            event=json.loads(s.events_path.read_text().splitlines()[0]);self.assertEqual(event['status'],'SKIPPED')
            self.assertFalse(event['measurement_result_created']);self.assertNotIn('value',event)
    def test_retest_invalidates_downstream_results_but_preserves_audit(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));s.start();self.tick(s);self.assertEqual(len(s.sequence.results),2)
            self.assertTrue(self.expert(s,'RETEST',step_id=s.first));self.assertEqual(s.sequence.results,{})
            self.assertEqual(len(s.records.read_text().splitlines()),2)
            self.assertTrue(all(not row['current_evidence'] for row in s.state()['history']))
            self.tick(s);self.assertEqual(len(s.sequence.results),2);self.assertEqual(len(s.records.read_text().splitlines()),4)
    def test_previous_test_requires_a_fresh_measurement(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));s.start();self.tick(s)
            self.assertTrue(self.expert(s,'PREVIOUS'));self.assertEqual(s.current,s.first)
            self.assertIsNone(s.residual);self.assertIsNone(s.value);self.assertEqual(s.sequence.results,{})
            self.assertTrue(self.expert(s,'PROCEED'));self.assertEqual(s.status,'MEASURING')
    def test_manual_override_and_setting_change_recalculate_sequence(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));s.start();self.tick(s)
            before=s.sequence.revision;self.assertTrue(self.expert(s,'MANUAL_OVERRIDE'))
            self.assertEqual(s.control.mode,'MANUAL');self.assertGreater(s.sequence.revision,before)
            before=s.sequence.revision
            cmd={'request_id':'manual-setting','expected_revision':s.control.revision,'action':'SELECT','function':'VOLT:DC','range':30.}
            self.assertTrue(s.control_request(cmd));self.assertGreater(s.sequence.revision,before)
    def test_stale_expert_action_and_replay_cannot_skip_new_test(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));cmd={'request_id':'skip','expected_revision':0,'expected_plan_revision':0,'action':'SKIP'}
            self.assertTrue(s.expert_request(cmd));rev=s.sequence.revision
            self.assertTrue(s.expert_request(cmd));self.assertEqual(s.sequence.revision,rev)
            self.assertFalse(s.expert_request(cmd|{'request_id':'new'}));self.assertEqual(s.sequence.revision,rev)
    def test_alternative_suggestion_does_not_fabricate_steps_or_faults(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));self.assertTrue(self.expert(s,'SUGGEST_ALTERNATIVE'))
            self.assertEqual(s.sequence.results,{});self.assertEqual(s.sequence.snapshot()['alternatives'],[])
            self.assertFalse(s.records.exists())
    def test_registered_independent_alternative_is_available_after_skip(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));from session_engine import Session
            first=s.steps[s.first];alt=replace(first,id='independent',test_name='Independent fixture voltage',within=None)
            s=Session([*s.steps.values(),alt],s.photo,s.width,s.height,s.instrument,s.records,clock=lambda:self.now)
            self.assertTrue(self.expert(s,'SKIP'));self.assertEqual(s.sequence.recommended,'independent')
            self.assertTrue(self.expert(s,'PROCEED'));self.assertEqual(s.current,'independent')
    @unittest.skipUnless((Path(__file__).resolve().parents[1]/'diagnostics/cases/mechanic-gan-110w/case.json').exists(),'owner case record is not part of the public release')
    def test_actual_charger_case_does_not_claim_missing_photos_or_short(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/'photos').mkdir();source=Path(__file__).resolve().parents[1]/'diagnostics/cases/mechanic-gan-110w/case.json'
            (root/'case.json').write_bytes(source.read_bytes());case=CaseWorkspace(root)
            self.assertEqual(case.status,'CASE_BLOCKED');self.assertIsNone(case.state()['photo_sha256'])
            self.assertFalse(case.expert_request({'action':'PROCEED'}));self.assertIsNone(case.case['defective_component'])
            asset=case.import_photo(self.jpeg(6),'main.jpg');self.assertEqual(case.status,'PHOTO_REVIEW')
            self.assertEqual((root/'photos'/asset['file']).read_bytes(),self.jpeg(6));self.assertEqual(case.case['probe_points'],[])

if __name__=='__main__':unittest.main()
