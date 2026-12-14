import unittest
from cooling_policy import cooling_request

class CoolingPolicyTests(unittest.TestCase):
    def request(self, temp, **kwargs):
        return cooling_request(temp, **dict(sensor_valid=True, fan_proven=True, **{}) | kwargs)

    def test_temperature_bands(self):
        for temp, duty in [(25,0),(40,35),(45,65),(55,100),(69,100)]:
            with self.subTest(temp=temp):
                result = self.request(temp)
                self.assertEqual(result.duty_percent,duty)
                self.assertFalse(result.inhibit_requested)

    def test_hysteresis(self):
        self.assertEqual(self.request(38,previous_duty=35).duty_percent,35)
        self.assertEqual(self.request(36,previous_duty=35).duty_percent,0)

    def test_prespin(self):
        self.assertGreater(self.request(25,heat_requested=True).duty_percent,0)
        self.assertTrue(self.request(25,heat_requested=True,fan_proven=False).inhibit_requested)

    def test_faults(self):
        for result in [self.request(70),self.request(50,fan_proven=False),
                       self.request(25,latched_fault=True),
                       self.request(float('nan')),self.request(25,sensor_valid=False)]:
            self.assertTrue(result.inhibit_requested)
            self.assertEqual(result.duty_percent,100)

    def test_manual_full_cannot_override_fault(self):
        self.assertEqual(self.request(25,manual_full=True).duty_percent,100)
        self.assertTrue(self.request(25,manual_full=True,latched_fault=True).inhibit_requested)

if __name__ == "__main__":
    unittest.main()
