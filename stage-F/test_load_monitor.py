import math,unittest
from pathlib import Path
import xml.etree.ElementTree as ET
from audit_load_monitor import bounds,transfer
from load_monitor_source import parts


class LoadMonitorTests(unittest.TestCase):
    def test_thirty_volts_four_amps_trips_power_while_current_remains_below_trip(self):
        point=transfer(30,2,2)
        self.assertTrue(point['power_fault'])
        self.assertFalse(point['current_fault'])

    def test_same_current_is_permitted_below_power_threshold(self):
        self.assertFalse(transfer(10,2,2)['power_fault'])
        self.assertFalse(transfer(10,2,2)['current_fault'])

    def test_current_comparator_is_independent_of_voltage_and_branch_split(self):
        for a,b in ((2.5,2.5),(4,1),(1,4),(5,0)):
            self.assertTrue(transfer(0,a,b)['current_fault'])
        self.assertAlmostEqual(transfer(10,1,3)['power_signal_V'],transfer(10,2,2)['power_signal_V'])

    def test_full_scale_error_and_tolerances_fit_below_ceilings_without_qualification(self):
        report=bounds()
        self.assertLess(report['conditional_latest_power_trip_W'],100)
        self.assertLess(report['conditional_latest_current_trip_A'],5)
        self.assertEqual(report['assumptions']['multiplier_total_error_V'],.3)
        self.assertFalse(report['qualified_100W_cutoff'])
        self.assertFalse(report['load_harness_integrated'])
        self.assertFalse(report['energized_operation_authorized'])

    def test_soic_multiplier_pinout_and_comparator_fault_polarity(self):
        p={x.ref:x for x in parts()}
        self.assertEqual(p['U5'].pins,{1:'I_TOTAL',2:'POWER_0',3:'POWER_N15',4:'POWER_0',
            5:'POWER_PRODUCT',6:'POWER_P15',7:'V_QUARTER',8:'POWER_0'})
        self.assertEqual((p['U7'].pins[1],p['U7'].pins[7]),('OC_FAULT_N','OC_FAULT_N'))
        self.assertEqual((p['U7'].pins[2],p['U7'].pins[3]),('POWER_PRODUCT','P_TRIP'))

    def test_native_netlist_and_values_match_the_component_source(self):
        root=ET.parse(Path(__file__).resolve().parent/'electronics/load_monitor/native.net.xml').getroot()
        values={x.attrib['ref']:x.findtext('value') for x in root.findall('./components/comp')}
        actual={}
        for net in root.findall('./nets/net'):
            for node in net.findall('node'):actual[(node.attrib['ref'],int(node.attrib['pin']))]=net.attrib['name'].lstrip('/')
        for p in parts():
            self.assertEqual(values[p.ref],p.value)
            for pin,net in p.pins.items():self.assertEqual(actual[(p.ref,pin)],net)

    def test_nonfinite_reverse_and_out_of_range_inputs_are_rejected(self):
        for values in ((math.nan,1,1),(10,math.inf,1),(-1,1,1),(10,-1,1),(31,1,1),(10,3,3),(50,5,5)):
            with self.assertRaises(ValueError):transfer(*values)


if __name__=='__main__':unittest.main()
