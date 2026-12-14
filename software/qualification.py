"""Evidence-based engineering screen. Price NEVER controls conformity or outputs."""
import argparse
import json
import math
from pathlib import Path


def screen(baseline, module_id, candidate):
    if baseline.get("schema") != 1 or baseline.get("cost_policy", {}).get("is_hard_constraint") is not False:
        raise ValueError("Unsupported baseline or prohibited hard budget gate")
    if module_id not in baseline["modules"]:
        raise ValueError("Unknown module")
    standard=baseline["modules"][module_id]
    failures=[]; missing=[]
    evidence=candidate.get("metrics", {})
    for criterion in standard["criteria"]:
        metric=criterion["metric"]
        observed=evidence.get(metric)
        if not isinstance(observed, dict) or observed.get("verification") != "VERIFIED" or not observed.get("source"):
            missing.append(metric); continue
        value=observed.get("value")
        if (isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value)
                or observed.get("unit") != criterion["unit"]):
            failures.append({"metric":metric,"reason":"Invalid finite number or unit"}); continue
        target=criterion["value"]
        op=criterion["op"]
        if op not in ("ge","le","eq"): raise ValueError("Unsupported comparison")
        passes={"ge":value>=target,"le":value<=target,"eq":value==target}[op]
        if not passes:
            failures.append({"metric":metric,"value":value,"required":target,
                             "op":op,"authority":criterion["authority"]})
    if failures: status="DOES_NOT_MEET_SCREENING_BASELINE"
    elif missing or standard["open_requirements"]: status="EVIDENCE_OR_REQUIREMENTS_INCOMPLETE"
    else: status="SCREENING_PASS_NOT_QUALIFIED"
    return {"module":module_id,"candidate":candidate.get("id","UNNAMED"),"baseline_revision":baseline["revision"],
            "status":status,"failures":failures,"missing_evidence":missing,
            "open_requirements":standard["open_requirements"],
            "cost_is_blocker":False,"estimated_cost_php":candidate.get("estimated_cost_php"),
            "physical_qualification":False,"procurement_authorized":False,
            "deviation_approved":False,
            "note":"Documentary numerical screening only; full reference-standard tests, licensing and system safety remain required. Draft criteria are not owner-approved specification changes."}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module")
    parser.add_argument("candidate",type=Path)
    parser.add_argument("--baseline",type=Path,default=Path(__file__).resolve().parents[1]/"engineering_baseline.json")
    args=parser.parse_args()
    print(json.dumps(screen(json.loads(args.baseline.read_text(encoding="utf-8")),args.module,
                            json.loads(args.candidate.read_text(encoding="utf-8"))),indent=2,allow_nan=False))
