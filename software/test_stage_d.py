import unittest,tempfile,itertools,hashlib,threading,json,urllib.request,urllib.error
from pathlib import Path
from measurement_math import resistance,capacitance_constant_current,esr_complex,AutoRange
from visual_app import demo_session,make_server
from session_engine import Session,Step
from workstation import Reading,Capabilities,Rejected

class StageDTests(unittest.TestCase):
    def test_ohms_calibration_does_not_hide_negative_or_invalid_excitation(self):
        self.assertAlmostEqual(resistance(.101,.001,1),100)
        for args in ((.1,0,0),(.1,.001,200),(float('nan'),.001,0)):
            with self.assertRaises(ValueError):resistance(*args)
    def test_capacitance_uses_leakage_corrected_segment(self):
        self.assertAlmostEqual(capacitance_constant_current(0,1,.1,2,.001,.0001),90e-6)
        with self.assertRaises(ValueError):capacitance_constant_current(0,1,.1,2,.001,.002)
    def test_complex_esr_removes_fixture_without_magnitude_error(self):
        r=esr_complex(.002,-.01,.01,0,.05,0)
        self.assertAlmostEqual(r['ESR_ohm'],.15)
        self.assertAlmostEqual(r['reactance_ohm'],-1)
        with self.assertRaises(ValueError):esr_complex(0,0,0,0)
    def test_range_hysteresis_contact_and_top_overrange(self):
        r=AutoRange((.3,3,30),2)
        self.assertEqual(r.request(.1,contact_valid=False),2)
        self.assertEqual([r.request(.1) for _ in range(3)],[2,2,1])
        self.assertEqual(r.request(2.9),2)
        with self.assertRaises(OverflowError):r.request(31)
    def test_automatic_record_then_branch_without_user_next(self):
        with tempfile.TemporaryDirectory() as t:
            s=demo_session(Path(t));now=[10.0];s.clock=lambda:now[0];s.start()
            for _ in range(15):now[0]+=.1;s.tick()
            self.assertEqual(s.status,'COMPLETE');self.assertEqual(len(s.history),2)
            lines=s.records.read_text().splitlines();self.assertEqual(len(lines),2)
            self.assertTrue(all(json.loads(x)['verification']=='SIMULATED' for x in lines))
            s.tick();self.assertEqual(len(s.history),2)
    def test_stop_blocks_later_read_and_restart(self):
        with tempfile.TemporaryDirectory() as t:
            s=demo_session(Path(t));s.start();s.stop();s.tick()
            self.assertEqual(s.status,'STOPPED');self.assertEqual(s.history,[])
            with self.assertRaises(Rejected):s.start()
    def test_physical_or_changed_photo_cannot_use_simulated_approval(self):
        with tempfile.TemporaryDirectory() as t:
            s=demo_session(Path(t));s.instrument.capabilities=Capabilities('UNQUALIFIED',frozenset({'VOLT:DC'}))
            # A real plan still requires qualified isolation.
            from dataclasses import replace
            first=s.steps[s.first];p=replace(first.plan,simulated=False)
            s.steps[s.first]=replace(first,plan=p);s.start()
            self.assertEqual(s.status,'BLOCKED')
            s=demo_session(Path(t));s.photo.write_bytes(b'changed')
            with self.assertRaises(Rejected):s.svg()
            s.start();self.assertEqual(s.status,'BLOCKED');self.assertEqual(s.history,[])
    def test_unknown_contact_never_progresses(self):
        with tempfile.TemporaryDirectory() as t:
            s=demo_session(Path(t));now=[10.0];s.clock=lambda:now[0]
            original=s.instrument.read
            from dataclasses import replace
            s.instrument.read=lambda target,when:replace(original(target,when),contact='UNKNOWN')
            s.start()
            for _ in range(20):now[0]+=.1;s.tick()
            self.assertEqual(s.history,[]);self.assertEqual(s.status,'MEASURING')
    def test_local_http_serves_original_overlay_rejects_cross_origin(self):
        with tempfile.TemporaryDirectory() as t:
            s=demo_session(Path(t));server=make_server(s,0)
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            base=f'http://127.0.0.1:{server.server_port}'
            try:
                with urllib.request.urlopen(base+'/') as r:page=r.read().decode()
                self.assertIn('Original bytes preserved',page)
                self.assertIn('<title>Guided Probe Workstation</title>',page)
                token=page.split('name="session-token" content="')[1].split('"')[0]
                bad=urllib.request.Request(base+'/start',data=b'',headers={'X-Session-Token':token,'Origin':'https://example.com'})
                try:urllib.request.urlopen(bad)
                except urllib.error.HTTPError as exc:self.assertEqual(exc.code,403);exc.close()
                else:self.fail('Cross-origin request was accepted')
                req=urllib.request.Request(base+'/start',data=b'',headers={'X-Session-Token':token,'Origin':base})
                with urllib.request.urlopen(req) as r:self.assertEqual(json.load(r)['status'],'MEASURING')
                with urllib.request.urlopen(base+'/overlay.svg') as r:self.assertIn(b'data:image/png;base64,',r.read())
            finally:server.shutdown();server.stop_worker();server.server_close();worker.join()

if __name__=='__main__':unittest.main()
