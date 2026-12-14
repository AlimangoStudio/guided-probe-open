"""Read-only artifact checks; no electrical or KiCad validation claimed."""
from pathlib import Path
import hashlib
import json
import zipfile
import xml.etree.ElementTree as ET
import fitz

root=Path(__file__).resolve().parent
bad=[]
for line in (root/"SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
    expected,name=line.split("  ",1)
    if hashlib.sha256((root/name).read_bytes()).hexdigest()!=expected: bad.append(name)
assert not bad,bad
records=json.loads((root/"upstream-audit.json").read_text(encoding="utf-8"))
assert len(records)==10 and all(len(r["commit"])==40 and not r["tree_truncated"] for r in records)
for row in json.loads((root/"references/MartinD-MIT/SOURCE.json").read_text(encoding="utf-8")):
    f=root/"references/MartinD-MIT"/row["path"]
    assert hashlib.sha256(f.read_bytes()).hexdigest()==row["sha256"]
    if f.suffix in (".sch",".brd"): assert ET.parse(f).getroot().tag=="eagle"
# The private case record and the PDF build of the engineering report are not part of the
# public release (see README, "What is intentionally not included"); check them only if present.
case=root/"diagnostics/cases/mechanic-gan-110w"
if case.is_dir():
    for folder in ("photos","schematics","annotations","measurements","diagnosis"):
        assert (case/folder).is_dir()
    data=json.loads((case/"case.json").read_text())
    assert not data["probe_points"] and data["defective_component"] is None
if (root/"ENGINEERING-REPORT.pdf").is_file():
    doc=fitz.open(root/"ENGINEERING-REPORT.pdf")
    assert len(doc)>=8
    assert all(p.get_text().strip() for p in doc)
reference=fitz.open(root/"REFERENCE-STANDARD.pdf")
assert len(reference)>=3 and all(p.get_text().strip() for p in reference)
summary=json.loads((root/"sourcing-summary.json").read_text())
assert summary["alternative_rows"]==216 and summary["cost_is_hard_constraint"] is False
archive=root/"Guided-Probe-Module1-2026-12-07.zip"
stage=root/'stage-C'
release=json.loads((stage/'design.json').read_text())
geometry=json.loads((stage/'mechanical/geometry-checks.json').read_text())
assert all(c['pass'] for c in geometry['checks'])
assert geometry['design_sha256']==hashlib.sha256((stage/'design.json').read_bytes()).hexdigest()
structure=json.loads((stage/'electronics/source-structure-checks.json').read_text())
assert sum(row['components'] for row in structure)==93
assert all(row['native_KiCad_ERC_DRC']=='NOT_RUN' and not row['fabrication_released'] for row in structure)
assert not list(stage.rglob('*.stl')) and not list(stage.rglob('*.3mf')) and not list(stage.rglob('*.gbr'))
stage_d=root/'stage-D'
fit=json.loads((stage_d/'unpowered-fit/RELEASE.json').read_text())
assert fit['owner_authorized'] and not fit['energized_operation_authorized']
assert not fit['electrical_fabrication_authorized'] and len(fit['parts'])==25
for part in fit['parts']:
    for row in part['files']:
        assert hashlib.sha256((stage_d/'unpowered-fit'/row['file']).read_bytes()).hexdigest()==row['sha256']
for row in json.loads((stage_d/'native-checks/summary.json').read_text()):
    ext='kicad_sch' if row['check']=='erc' else 'kicad_pcb'
    assert hashlib.sha256((stage_d/'electronics'/row['board']/(row['board']+'.'+ext)).read_bytes()).hexdigest()==row['input_sha256']
    assert not row['fabrication_released']
assert not list(stage_d.rglob('*.gbr')) and not any(json.loads((stage_d/'design.json').read_text())['release'].values())
stage_e=root/'stage-E'
results=json.loads((stage_e/'test-results/summary.json').read_text())
assert results['tests']==78 and results['energized_release'] is False and results['firmware_compiled'] is False
assert all(row['exit_code']==0 for row in results['runs']+results['final_targeted_rechecks'])
for row in json.loads((stage_e/'native-checks/summary.json').read_text()):
    ext='kicad_sch' if row['check']=='erc' else 'kicad_pcb'
    source=stage_e/'electronics/hmi_interface'/('hmi_interface.'+ext)
    assert hashlib.sha256(source.read_bytes()).hexdigest()==row['input_sha256']
    assert not row['fabrication_released']
assert not list(stage_e.rglob('*.gbr')) and not list(stage_e.rglob('*.stl')) and not list(stage_e.rglob('*.3mf'))
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    assert any(name.endswith("references/MartinD-MIT/LICENSE") for name in z.namelist())
    assert not any('/.tooling/' in name for name in z.namelist())
    assert any(name.endswith('stage-C/mechanical/assembly_REVIEW.step') for name in z.namelist())
print(json.dumps({"status":"VERIFIED_ARTIFACT_INTEGRITY_ONLY","repositories":len(records),
                  "pdf_pages":len(doc),"reference_pdf_pages":len(reference),"sourcing_assessments":summary["alternative_rows"],"source_xml_files":4,"checksum_mismatches":bad,
                  "zip":str(archive),"charger_fault_identified":False},indent=2))
