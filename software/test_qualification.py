import copy
import csv
import json
from pathlib import Path
import unittest
from qualification import screen

ROOT=Path(__file__).resolve().parents[1]


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.baseline=json.loads((ROOT/"engineering_baseline.json").read_text())
        self.candidate={"id":"SYNTHETIC_SUPPLY_SCREEN","estimated_cost_php":50000,"metrics":{}}
        for item in self.baseline["modules"]["M04"]["criteria"]:
            self.candidate["metrics"][item["metric"]]={"value":item["value"],"unit":item["unit"],
                "verification":"VERIFIED","source":"synthetic test fixture; not a real product"}

    def test_expensive_conforming_candidate_is_not_cost_blocked(self):
        result=screen(self.baseline,"M04",self.candidate)
        self.assertEqual(result["status"],"SCREENING_PASS_NOT_QUALIFIED")
        self.assertFalse(result["cost_is_blocker"])
        self.assertFalse(result["physical_qualification"])
        self.assertFalse(result["procurement_authorized"])

    def test_cheap_underpowered_candidate_is_rejected(self):
        self.candidate["estimated_cost_php"]=100
        self.candidate["metrics"]["continuous_power_capacity"]["value"]=100
        self.assertEqual(screen(self.baseline,"M04",self.candidate)["status"],"DOES_NOT_MEET_SCREENING_BASELINE")

    def test_larger_capacity_does_not_allow_higher_operating_limit(self):
        self.candidate["metrics"]["voltage_capacity"]["value"]=60
        self.assertEqual(screen(self.baseline,"M04",self.candidate)["status"],"SCREENING_PASS_NOT_QUALIFIED")
        self.candidate["metrics"]["system_voltage_ceiling"]["value"]=60
        result=screen(self.baseline,"M04",self.candidate)
        self.assertEqual(result["status"],"DOES_NOT_MEET_SCREENING_BASELINE")
        self.assertFalse(result["deviation_approved"])

    def test_unknown_missing_or_unverified_evidence_never_passes(self):
        for change in ("delete","UNVERIFIED","no_source"):
            c=copy.deepcopy(self.candidate)
            if change=="delete": del c["metrics"]["voltage_capacity"]
            elif change=="no_source": c["metrics"]["voltage_capacity"]["source"]=""
            else: c["metrics"]["voltage_capacity"]["verification"]=change
            self.assertEqual(screen(self.baseline,"M04",c)["status"],"EVIDENCE_OR_REQUIREMENTS_INCOMPLETE")

    def test_wrong_units_nan_boolean_rejected(self):
        for value,unit in ((float("nan"),"V"),(True,"V"),(30,"mV")):
            c=copy.deepcopy(self.candidate)
            c["metrics"]["voltage_capacity"].update(value=value,unit=unit)
            self.assertEqual(screen(self.baseline,"M04",c)["status"],"DOES_NOT_MEET_SCREENING_BASELINE")

    def test_open_generator_envelope_cannot_be_silently_completed(self):
        result=screen(self.baseline,"M11",{"id":"CHEAP_DDS","estimated_cost_php":500,"metrics":{}})
        self.assertEqual(result["status"],"EVIDENCE_OR_REQUIREMENTS_INCOMPLETE")
        self.assertTrue(result["open_requirements"])

    def test_aggregate_scope_rate_is_not_per_channel_rate(self):
        metrics={}
        for c in self.baseline["modules"]["M10"]["criteria"]:
            metrics[c["metric"]]={"value":c["value"],"unit":c["unit"],"verification":"VERIFIED","source":"fixture"}
        del metrics["sample_rate_two_active_per_channel"]
        metrics["aggregate_sample_rate"]={"value":500,"unit":"MSps","verification":"VERIFIED","source":"fixture"}
        self.assertIn("sample_rate_two_active_per_channel",screen(self.baseline,"M10",{"metrics":metrics})["missing_evidence"])

    def test_all_component_and_module_groups_have_six_sourcing_routes(self):
        with (ROOT/"ALTERNATIVE-SOURCING.csv").open(encoding="utf-8-sig",newline="") as f:
            rows=list(csv.DictReader(f))
        groups={}
        for r in rows:
            groups.setdefault((r["Level"],r["ID"]),set()).add(r["Route"])
            self.assertTrue(r["Specifications"] and r["Validation_required"] and r["Source_URL"])
            self.assertEqual(r["Procurement_status"],"NOT_AUTHORIZED")
        self.assertEqual(len(groups),36)
        self.assertEqual(len(rows),216)
        expected={"OPEN_SOURCE","COMMERCIAL","LOWER_COST_EQUIVALENT","SECOND_HAND","RECOVERED_REPURPOSED","CUSTOM_PCBA"}
        self.assertTrue(all(v==expected for v in groups.values()))

    def test_no_approved_deviations_or_hard_cost_gate(self):
        deviations=json.loads((ROOT/"deviations.json").read_text())
        self.assertEqual(deviations["approved_deviations"],[])
        self.assertFalse(deviations["cost_is_engineering_blocker"])
        bad=copy.deepcopy(self.baseline)
        bad["cost_policy"]["is_hard_constraint"]=True
        with self.assertRaises(ValueError): screen(bad,"M04",self.candidate)


if __name__=="__main__": unittest.main(verbosity=2)
