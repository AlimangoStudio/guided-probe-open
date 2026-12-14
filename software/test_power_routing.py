import unittest
from dataclasses import replace
from power_routing import DutPowerPlan, screen_power_plan


class PowerRoutingTests(unittest.TestCase):
    def setUp(self):
        self.plan = DutPowerPlan(
            'Synthetic fixture', 'Secondary regulator',
            'VERIFIED_LOW_VOLTAGE_DC_RAIL', 12, 0.1,
            'fixture-positive', 'fixture-return', 'Synthetic fixture evidence', 'VERIFIED',
            'Powering the secondary regulator separately checks whether its output remains stable under controlled input power.')

    def test_accepted_offline_screen_cannot_enable_or_claim_mains_test(self):
        result = screen_power_plan(self.plan)
        self.assertEqual(result['requested_power_ceiling_W'], 1.2)
        self.assertFalse(result['output_enable_authorized'])
        self.assertFalse(result['mains_stage_verified_by_this_test'])
        self.assertFalse(result['physical_measurement_performed'])
        self.assertEqual(result['status'], 'BLOCKED')

    def test_mains_and_unimplemented_pd_routes_are_rejected(self):
        for kind in ('MAINS_AC', 'MAINS_DC', 'USB_PD', 'UNKNOWN'):
            with self.assertRaises(ValueError):
                screen_power_plan(replace(self.plan, connection_kind=kind))

    def test_preserves_thirty_volt_five_amp_limits_and_rejects_invalid_values(self):
        self.assertEqual(screen_power_plan(replace(self.plan, voltage_V=30, current_limit_A=5))['requested_power_ceiling_W'], 150)
        for voltage, current in ((31, 1), (12, 6), (float('nan'), 1), (True, 1), (12, 0), (0, 1)):
            with self.assertRaises(ValueError):
                screen_power_plan(replace(self.plan, voltage_V=voltage, current_limit_A=current))

    def test_markings_do_not_become_verified_connection_points(self):
        result = screen_power_plan(replace(self.plan, voltage_V=21, connection_status='UNVERIFIED',
                                          positive_point='', return_point='', connection_evidence='Owner reported PCB marking'))
        self.assertEqual(len(result['blockers']), 3)
        self.assertEqual(result['connection_evidence_status'], 'UNVERIFIED')
        self.assertFalse(result['output_enable_authorized'])
        result = screen_power_plan(replace(self.plan, return_point=self.plan.positive_point))
        self.assertEqual(len(result['blockers']), 3)

    def test_learning_purpose_is_mandatory(self):
        with self.assertRaises(ValueError):
            screen_power_plan(replace(self.plan, why_this_test=''))

    def test_continuity_and_other_excitation_cannot_share_a_powered_plan(self):
        for mode in ('CONT', 'RES', 'DIOD', 'CAP', 'ESR', 'LOWR', 'UNKNOWN'):
            with self.assertRaises(ValueError):
                screen_power_plan(replace(self.plan, measurement_function=mode))


if __name__ == '__main__':
    unittest.main()
