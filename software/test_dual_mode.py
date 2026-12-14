import unittest,tempfile,json,hashlib,urllib.request,urllib.error,threading
from dataclasses import replace,asdict
from pathlib import Path
from visual_app import demo_session,make_server
from workstation import Rejected,Capabilities,SimulatedMeter
from learning import validate_why
from session_engine import Session,load_steps
from panel_link import PanelProtocol,SerialPanelWorker
from measurement_math import AutoRange

class DualModeTests(unittest.TestCase):
    def session(self,path):
        s=demo_session(path);self.now=10.;s.clock=lambda:self.now
        return s
    def command(self,s,**fields):
        return {'request_id':str(s.control.revision)+hashlib.sha256(repr(fields).encode()).hexdigest()[:12],'expected_revision':s.control.revision,**fields}
    def advance(self,s,n=15):
        for _ in range(n):self.now+=.1;s.tick()
    def manual(self,s):
        self.assertTrue(s.control_request(self.command(s,action='MODE',mode='MANUAL')))
    def test_why_required_single_sentence_preferred_length_is_advisory(self):
        for value in (None,'','Checks the rail. Checks the diode.','Two lines\nhere.','No terminal punctuation',
                      'This test checks whether everything is working correctly.','This measurement confirms the regulator is faulty.'):
            with self.assertRaises(Rejected):validate_why(value)
        self.assertFalse(validate_why('Measures rail voltage.')['preferred_length'])
        self.assertTrue(validate_why('Measuring the output capacitor voltage identifies residual charge before applying resistance test current.')['preferred_length'])
    def test_missing_purpose_cannot_be_loaded_or_silently_generated(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));step=s.steps[s.first];row=asdict(step);row['instrument_setup']={'instrument':'meter','function':'VOLT:DC','range':'AUTO'}
            del row['why_this_test']
            with self.assertRaises(Rejected):load_steps([row])
            row['why_this_test']=step.why_this_test;self.assertEqual(load_steps([row])[0].why_this_test,step.why_this_test)
    def test_explanation_saved_with_step_setup_power_and_execution(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));s.start();self.advance(s)
            rows=[json.loads(x) for x in s.records.read_text().splitlines()]
            self.assertEqual(len(rows),2)
            for row in rows:
                self.assertIn('why_this_test',row['diagnostic_step']);self.assertEqual(row['diagnostic_step']['power_state'],'SIMULATED')
                self.assertEqual(row['execution']['operating_mode'],'AI')
    def test_manual_fixed_range_acquires_without_advancing_ai(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));self.manual(s)
            self.assertTrue(s.control_request(self.command(s,action='SELECT',instrument='meter',function='VOLT:DC',range=30.)))
            self.advance(s,25)
            self.assertEqual(s.status,'MANUAL_MEASURING');self.assertEqual(len(s.history),1)
            self.assertEqual(s.history[0]['operating_mode'],'MANUAL');self.assertEqual(s.current,s.first)
    def test_manual_different_function_does_not_inherit_ai_markers_or_diagnosis(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));self.manual(s)
            self.assertTrue(s.control_request(self.command(s,action='SELECT',instrument='meter',function='RES',range=3000.)))
            self.advance(s)
            self.assertFalse(s.state()['diagnostic_step_active']);self.assertIsNone(s.state()['why_this_test'])
            self.assertNotIn('circle',s.svg());self.assertIn('data:image/png;base64,',s.svg())
            row=json.loads(s.records.read_text().splitlines()[0]);self.assertEqual(row['record_kind'],'MANUAL_MEASUREMENT')
            self.assertIsNone(row['diagnostic_step']);self.assertIsNone(row['diagnosis']);self.assertFalse(row['probe_points_verified'])
    def test_resume_ai_rechecks_plan_and_reconfigures(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));s.start();self.manual(s)
            s.control_request(self.command(s,action='SELECT',function='RES',range=3000.))
            s.control_request(self.command(s,action='MODE',mode='AI'))
            self.assertEqual(s.status,'AI_PAUSED');s.start()
            self.assertEqual(s.control.setting.function,'VOLT:DC');self.assertTrue(s.state()['why_this_test'])
    def test_stale_and_duplicate_requests_do_not_repeat_switching(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));cmd=self.command(s,action='MODE',mode='MANUAL')
            self.assertTrue(s.control_request(cmd));rev=s.control.revision
            self.assertTrue(s.control_request(cmd));self.assertEqual(s.control.revision,rev)
            self.assertFalse(s.control_request({**cmd,'request_id':'another'}));self.assertEqual(s.control.revision,rev)
            self.assertFalse(s.control_request({**cmd,'mode':'AI'}));self.assertEqual(s.control.mode,'MANUAL')
    def test_clients_cannot_supply_safety_flags_or_exceed_ranges(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));self.manual(s)
            self.assertFalse(s.control_request(self.command(s,action='SELECT',function='VOLT:DC',range=300)))
            self.assertFalse(s.control_request(self.command(s,action='SELECT',function='RES',range=3000,guard_ok=True)))
            self.assertIsNone(s.control.setting)
    def test_physical_adapter_requires_independent_guard_for_every_origin(self):
        class Unqualified:
            capabilities=Capabilities('REAL',frozenset({'VOLT:DC'}),True)
            def abort(self):pass
            def configure_range(self,*a):raise AssertionError('Must not switch')
        for origin in ('WINDOWS','PANEL'):
            with tempfile.TemporaryDirectory() as t:
                s=self.session(Path(t));s.control.instruments['meter']=Unqualified();self.manual(s)
                step=s.steps[s.first];s.steps[s.first]=replace(step,plan=replace(step.plan,simulated=False),power_state='UNPOWERED')
                self.assertFalse(s.control_request(self.command(s,action='SELECT',function='VOLT:DC',range=30),origin=origin))
                self.assertEqual(s.status,'BLOCKED')
                self.assertIn('Independent hardware',s.error)
    def test_panel_and_windows_share_revision_and_acknowledged_state(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));panel=PanelProtocol(s)
            first=json.loads(panel.accept('HMI:HELLO ABCD1234')[10:]);self.assertEqual(first['revision'],s.control.revision)
            def event(seq,kind,**extra):
                return 'HMI:EVT '+json.dumps({'boot':'ABCD1234','seq':seq,'revision':s.control.revision,'kind':kind,**extra})
            panel.accept(event(1,'ADJUST',delta=1)) # MODE draft -> MANUAL
            panel.accept(event(2,'APPLY'))
            self.assertEqual(s.control.mode,'MANUAL');self.assertEqual(s.control.last_origin,'PANEL')
            duplicate=event(2,'APPLY');revision=s.control.revision;panel.accept(duplicate);self.assertEqual(s.control.revision,revision)
            s.control_request(self.command(s,action='SELECT',function='VOLT:DC',range=30.))
            frame=json.loads(panel.snapshot()[10:]);self.assertEqual(frame['revision'],s.state()['controls']['revision'])
            self.assertTrue(frame['lines'][0].startswith('MANUAL'));self.assertTrue(all(len(x)<=21 for x in frame['lines']))
    def test_panel_draft_cannot_overwrite_newer_windows_setting(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));panel=PanelProtocol(s);panel.accept('HMI:HELLO ABCD1234')
            panel.accept('HMI:EVT '+json.dumps({'boot':'ABCD1234','seq':1,'revision':0,'kind':'ADJUST','delta':1}))
            self.manual(s)
            panel.accept('HMI:EVT '+json.dumps({'boot':'ABCD1234','seq':2,'revision':0,'kind':'APPLY'}))
            self.assertEqual(s.control.last_origin,'WINDOWS');self.assertIn('State changed',panel.navigator.message)
    def test_top_range_accepts_29V_but_rejects_31V(self):
        r=AutoRange((.3,3.,30.),2);self.assertEqual(r.request(29),2)
        with self.assertRaises(OverflowError):r.request(31)
    def test_manual_autorange_resets_stability_and_gates_each_range_change(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));self.manual(s);s.control_request(self.command(s,action='SELECT',function='RES',range='AUTO'))
            rev=s.control.revision;self.advance(s,20)
            self.assertGreater(s.control.revision,rev);self.assertEqual(s.control.setting.effective_range,3000.)
            self.assertEqual(s.control.setting.requested_range,'AUTO');self.assertEqual(len(s.history),1)
    def test_unknown_panel_frames_and_uncommissioned_link_are_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));panel=PanelProtocol(s)
            with self.assertRaises(Rejected):panel.accept('HMI:EVT {}')
            with self.assertRaises(PermissionError):SerialPanelWorker(s,'COM1')
    def test_energized_resistance_is_denied_for_ai_windows_and_panel(self):
        from control_model import ControlAuthority
        from workstation import Reading
        class Physical:
            capabilities=Capabilities('QUALIFICATION_FIXTURE',frozenset({'RES'}),True,True)
            def abort(self):pass
            def configure_range(self,*args):raise AssertionError('Energized switching must never happen')
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));plan=replace(s.steps[s.first].plan,mode='RES',unit='OHM',simulated=False)
            for origin in ('AI','WINDOWS','PANEL'):
                a=ControlAuthority(Physical(),clock=lambda:10.,independent_guard=lambda p,power:True)
                a.mode='AI' if origin=='AI' else 'MANUAL'
                residual=Reading(1,plan.target,'VOLT:DC',.2,'V',10.,contact='VERIFIED')
                with self.assertRaises(Rejected):a.configure(plan,'UNPOWERED',origin=origin,requested_range=3000.,residual=residual)
                self.assertEqual(a.phase,'BLOCKED')
    def test_http_manual_requests_preserve_server_origin_and_reject_stale(self):
        with tempfile.TemporaryDirectory() as t:
            s=self.session(Path(t));server=make_server(s,0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            base=f'http://127.0.0.1:{server.server_port}'
            try:
                with urllib.request.urlopen(base) as r:html=r.read().decode()
                self.assertIn('id="why"',html);self.assertIn('<details id="details">',html)
                token=html.split('name="session-token" content="')[1].split('"')[0]
                command=self.command(s,action='MODE',mode='MANUAL')
                def post(c):return urllib.request.urlopen(urllib.request.Request(base+'/control',data=json.dumps(c).encode(),headers={'Origin':base,'X-Session-Token':token,'Content-Type':'application/json'}))
                with post(command) as r:self.assertEqual(json.load(r)['controls']['operating_mode'],'MANUAL')
                try:post({**command,'request_id':'stale'})
                except urllib.error.HTTPError as e:self.assertEqual(e.code,409);e.close()
                else:self.fail('Stale request accepted')
                self.assertEqual(s.control.last_origin,'WINDOWS')
            finally:server.shutdown();server.stop_worker();server.server_close();thread.join()

if __name__=='__main__':unittest.main()
