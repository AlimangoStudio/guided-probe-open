"""Validate actual NAND-netlist fault dominance and reset interlocking."""
import itertools,unittest
from pathlib import Path
import xml.etree.ElementTree as ET
from fault_latch_source import parts,load_revision


def reset_net(set_n,pulse,allow_off):
    byref={p.ref:p for p in parts()};values={'SET_N':set_n,'RESET_EDGE':pulse,'ALLOW_OFF':allow_off}
    # Evaluate non-latching gates from the component source, not a second circuit.
    for ref,a,b,out in (('U1',8,9,10),('U1',12,13,11),('U2',1,2,3)):
        pins=byref[ref].pins
        values[pins[out]]=not(values[pins[a]] and values[pins[b]])
    return values['RESET_N']


class FaultLatchTests(unittest.TestCase):
    def test_active_fault_always_prevents_the_invalid_simultaneous_latch_inputs(self):
        for pulse,allow_off in itertools.product((False,True),repeat=2):
            self.assertTrue(reset_net(False,pulse,allow_off))

    def test_reset_requires_a_physical_pulse_and_request_off_and_faults_clear(self):
        for set_n,pulse,allow_off in itertools.product((False,True),repeat=3):
            self.assertEqual(not reset_net(set_n,pulse,allow_off),set_n and pulse and allow_off)

    def test_latch_feedback_and_separate_comparator_output_are_present(self):
        byref={p.ref:p for p in parts()};u=byref['U1'].pins
        self.assertEqual((u[1],u[2],u[3]),('SET_N','FAULT_Q_N','FAULT_Q'))
        self.assertEqual((u[5],u[6],u[4]),('FAULT_Q','RESET_N','FAULT_Q_N'))
        load={p.ref:p for p in load_revision()}
        self.assertEqual(load['U3'].pins[1],'OC_FAULT_N')
        self.assertEqual(load['U3'].pins[7],'OC_FAULT_N')
        self.assertNotEqual(load['U3'].pins[1],'RELEASE_BASE')
        self.assertEqual(byref['Q1'].pins[3],'CLAMP_RELEASE')

    def test_exported_schematic_matches_the_reviewed_component_connections(self):
        root=Path(__file__).resolve().parent
        for name,factory in (('fault_latch',parts),('load_cc',load_revision)):
            native=ET.parse(root/'electronics'/name/'native.net.xml').getroot();actual={}
            for net in native.findall('./nets/net'):
                for node in net.findall('node'):
                    actual[(node.attrib['ref'],int(node.attrib['pin']))]=net.attrib['name'].lstrip('/')
            for part in factory():
                for pin,net in part.pins.items():
                    if not net.startswith('NC_'):self.assertEqual(actual[(part.ref,pin)],net)

    def test_held_button_has_no_dc_signal_path_to_the_edge_reset_input(self):
        byref={p.ref:p for p in parts()};self.assertEqual(byref['C1'].pins,{1:'RESET_RAW',2:'RESET_DRIVE'})
        self.assertEqual(byref['R7'].pins,{1:'RESET_DRIVE',2:'RESET_EDGE'})
        self.assertEqual(byref['R8'].pins,{1:'RESET_EDGE',2:'POWER_0'})
        self.assertFalse(any(set(p.pins.values())=={'RESET_RAW','RESET_EDGE'} for p in parts() if p.ref.startswith('R')))


if __name__=='__main__':unittest.main()
