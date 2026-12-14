from pathlib import Path
import tempfile,unittest,json
from visual_app import demo_session
from panel_link import PanelProtocol
from dps_supply import Dps5005,single_write,encode_setpoints
from transports import crc16_modbus,TransportFault

class Bus:
    def __init__(self):self.regs=[0,0,2100,2000,4200,3600,0,0,0,0,5,5005,12];self.writes=[]
    def exchange(self,request):
        if request[1]==6:
            reg=int.from_bytes(request[2:4],'big');value=int.from_bytes(request[4:6],'big');self.regs[reg]=value;self.writes.append((reg,value));return request
        payload=bytes((request[0],3,len(self.regs)*2))+b''.join(v.to_bytes(2,'big') for v in self.regs)
        return payload+crc16_modbus(payload)
class Cutoff:
    def open_verified(self):return True

class SupplyPanelTests(unittest.TestCase):
    def test_vendor_24V_write_vector_and_no_output_on_capability(self):
        self.assertEqual(single_write(1,0,2400).hex(),'0106000009608fb2')
        for reg,value in ((9,1),(10,0),(0,3001),(1,5001)):
            with self.assertRaises((ValueError,PermissionError)):single_write(1,reg,value)
        with self.assertRaises(PermissionError):Dps5005(Bus()).enable()
    def test_30V_5A_envelope_and_command_resolution_are_preserved(self):
        self.assertEqual(encode_setpoints(30,5),(3000,5000))
        for v,i in ((30.01,1),(1,5.001),(float('nan'),1),(1.001,1),(True,1)):
            with self.assertRaises(ValueError):encode_setpoints(v,i)
    def test_unknown_read_current_scale_is_not_silently_assumed(self):
        state=Dps5005(Bus()).read_raw();self.assertIsNone(state['current_A']);self.assertEqual(state['current_counts'],2000)
        self.assertEqual(Dps5005(Bus(),current_read_decimals=3).read_raw()['current_A'],2.)
    def test_setpoint_writes_require_independent_open_disconnect(self):
        bus=Bus()
        with self.assertRaises(PermissionError):Dps5005(bus).set_while_off(24,1.5)
        self.assertEqual(bus.writes,[])
        d=Dps5005(bus,external_cutoff=Cutoff());d.set_while_off(24,1.5)
        self.assertEqual(bus.writes,[(9,0),(0,2400),(1,1500)])
    def test_unknown_module_identity_cannot_receive_writes(self):
        bus=Bus();bus.regs[11]=999
        with self.assertRaises(TransportFault):Dps5005(bus,external_cutoff=Cutoff()).set_while_off(24,1)
        self.assertEqual(bus.writes,[])
    def test_four_knob_workflow_skip_uses_displayed_plan_revision(self):
        with tempfile.TemporaryDirectory() as t:
            session=demo_session(Path(t));panel=PanelProtocol(session);panel.accept('HMI:HELLO ABCD1234')
            base={'boot':'ABCD1234','revision':0,'plan_revision':0,'field':'WORKFLOW'}
            panel.accept('HMI:EVT '+json.dumps(base|{'seq':1,'kind':'DIRECT_ADJUST','delta':1}))
            panel.accept('HMI:EVT '+json.dumps(base|{'seq':2,'kind':'DIRECT_APPLY'}))
            self.assertIn(session.first,session.sequence.skipped);self.assertEqual(session.sequence.results,{})
    def test_quick_glance_panel_frame_does_not_include_why_or_details(self):
        with tempfile.TemporaryDirectory() as t:
            session=demo_session(Path(t));panel=PanelProtocol(session);frame=json.loads(panel.accept('HMI:HELLO ABCD1234')[10:])
            self.assertNotIn('why_this_test',frame);self.assertNotIn('details',frame)
            self.assertEqual(len(frame['lines']),6);self.assertTrue(all(len(line)<=21 for line in frame['lines']))
    def test_missing_displayed_plan_revision_cannot_skip(self):
        with tempfile.TemporaryDirectory() as t:
            session=demo_session(Path(t));panel=PanelProtocol(session);panel.accept('HMI:HELLO ABCD1234')
            panel.navigator.field=panel.navigator.FIELDS.index('WORKFLOW');panel.navigator.draft=panel.navigator.values(session.state())|{'WORKFLOW':'SKIP'}
            with self.assertRaises(ValueError):panel.accept('HMI:EVT '+json.dumps({'boot':'ABCD1234','seq':1,'revision':0,'kind':'APPLY'}))
            self.assertEqual(session.sequence.skipped,set())

if __name__=='__main__':unittest.main()
