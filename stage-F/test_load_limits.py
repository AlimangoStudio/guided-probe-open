import unittest
from pathlib import Path
import xml.etree.ElementTree as ET
from audit_load_limits import audit
from fault_latch_source import load_revision


class LoadLimitTests(unittest.TestCase):
    def test_native_threshold_values_match_the_audited_source(self):
        root=ET.parse(Path(__file__).resolve().parent/'electronics/load_cc/native.net.xml').getroot()
        actual={p.attrib['ref']:p.findtext('value') for p in root.findall('./components/comp')}
        source={p.ref:p.value for p in load_revision()}
        for ref in ('R6','R7','R11','R12','U3'):self.assertEqual(actual[ref],source[ref])

    def test_branch_threshold_tolerance_budget_stays_below_five_amps(self):
        report=audit()
        self.assertTrue(report['hardware_fault_latch_harness_present'])
        self.assertLess(report['nominal_total_trip_A'],5)
        self.assertGreater(report['illustrative_worst_case_total_trip_A'],report['nominal_total_trip_A'])
        self.assertLess(report['illustrative_worst_case_total_trip_A'],5)
        self.assertLess(report['conditional_total_budget_trip_A'],5)
        self.assertFalse(report['global_current_cap_demonstrated'])
        self.assertFalse(report['energized_operation_authorized'])

    def test_current_only_comparators_do_not_establish_the_100W_envelope(self):
        report=audit()
        self.assertGreater(report['nominal_input_power_at_30V_and_branch_trip_W'],100)
        self.assertFalse(report['independent_100W_power_limit_present'])
        self.assertEqual(report['status'],'BLOCKED_ELECTRICAL_RELEASE')


if __name__=='__main__':unittest.main()
