"""Uncommissioned cooling policy model; never drives hardware or authorizes output."""
from dataclasses import dataclass
from math import isfinite

@dataclass(frozen=True)
class CoolingRequest:
    duty_percent: int
    inhibit_requested: bool
    reason: str

def cooling_request(temp_c, *, sensor_valid=False, fan_proven=False,
                    heat_requested=False, manual_full=False, latched_fault=False,
                    previous_duty=0):
    """Provisional thresholds only. Independent hardware must enforce protection.
    fan_proven must represent fresh tach/airflow validation, not commanded PWM.
    heat_requested includes anticipated dissipation, not just present output.
    """
    valid = (sensor_valid and isinstance(temp_c, (int, float))
             and not isinstance(temp_c, bool) and isfinite(temp_c)
             and -20 <= temp_c <= 125)
    if not valid:
        return CoolingRequest(100, True, "invalid temperature")
    if latched_fault or temp_c >= 70:
        return CoolingRequest(100, True, "thermal fault / latch")
    # Pre-spin before admitting heat; remain on during cooldown.
    duty = (100 if temp_c >= 55 else 65 if temp_c >= 45
            else 35 if temp_c >= 40 else 35 if previous_duty and temp_c >= 37
            else 0)
    if manual_full or heat_requested:
        duty = max(duty, 100 if manual_full else 35)
    if duty and not fan_proven:
        return CoolingRequest(100, True, "fan not proven")
    # This is a request, never a hardware permission signal.
    return CoolingRequest(duty, False, "cooling requested" if duty else "idle")
