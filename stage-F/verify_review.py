"""Verify current Stage F evidence without authorizing fabrication or operation."""
from pathlib import Path
import hashlib
import json
import struct
import subprocess

ROOT = Path(__file__).resolve().parent


def check_browser_evidence(project,report):
    expected={'software/visual/evidence.js','software/visual/index.html','software/visual_app.py',
              'software/visual/browser_checks/evidence_setup.js','software/visual/browser_checks/evidence_checks.js'}
    if report.get('status')!='PASS_SYNTHETIC_BROWSER_ONLY' or set(report.get('source_hashes',{}))!=expected:
        raise ValueError('Incomplete browser evidence source coverage')
    for field in ('physical_camera_opened','camera_commissioned','synchronized_sampling','diagnostic_authority',
                  'hardware_qualified','fabrication_released','energized_operation_authorized'):
        if report.get(field) is not False:raise ValueError('Unexpected camera qualification/release claim')
    for relative,digest in report['source_hashes'].items():
        if hashlib.sha256((project/relative).read_bytes()).hexdigest()!=digest:
            raise ValueError('Stale browser evidence: '+relative)
    return 'VERIFIED_SYNTHETIC_BROWSER_EVIDENCE_INTEGRITY_ONLY'


def check_native(folder, rows):
    outcomes = []
    for row in rows:
        suffix = 'kicad_sch' if row['check'] == 'erc' else 'kicad_pcb'
        source = folder / (folder.name + '.' + suffix)
        if hashlib.sha256(source.read_bytes()).hexdigest() != row['input_sha256']:
            raise ValueError('Stale native evidence: ' + str(source))
        if row['fabrication_released'] is not False:
            raise ValueError('Unexpected fabrication release')
        clean = (row['exit_code'] == 0 and not row['violations']
                 and not row.get('unconnected', row.get('unconnected_items', 0))
                 and not row.get('schematic_parity', row.get('parity_violations', 0)))
        outcomes.append(dict(check=row['check'], native_check_clean=clean,
                             unconnected_items=row.get('unconnected', row.get('unconnected_items', 0)),
                             violations=row['violations'],
                             ignored_checks=row.get('ignored_checks', 'See native report')))
    if sorted(row['check'] for row in rows) != ['drc', 'erc']:
        raise ValueError('Both native ERC and DRC evidence are required')
    return outcomes


def main():
    browser_report=ROOT/'pr3-browser-review.json';browser_status=None
    if browser_report.exists():browser_status=check_browser_evidence(ROOT.parent,json.loads(browser_report.read_text()))
    boards = []
    for name in ('controller', 'hmi_interface', 'meter_adc', 'meter_adc_four_layer', 'isolation_signal', 'fault_latch', 'load_cc', 'load_monitor'):
        report = ROOT / 'native-checks' / name / 'summary.json'
        if name == 'controller':
            report = ROOT / 'native-checks/summary.json'
        if not report.exists():
            raise ValueError('Missing current native report: ' + str(report))
        checks = check_native(ROOT / 'electronics' / name, json.loads(report.read_text()))
        boards.append(dict(board=name, checks=checks))
    firmware = json.loads((ROOT / 'firmware-build/manifest.json').read_text())
    source = ROOT.parent / 'firmware/hmi_console/hmi_console.ino'
    if hashlib.sha256(source.read_bytes()).hexdigest() != firmware['source_sha256']:
        raise ValueError('Stale firmware compilation evidence')
    if firmware['firmware_flashing_authorized'] or firmware['physical_communication_tested']:
        raise ValueError('Unexpected hardware qualification claim')
    mesh = (ROOT / 'mechanical/dummy_knob_UNPOWERED_MOCKUP.stl').read_bytes()
    count = struct.unpack_from('<I', mesh, 80)[0]
    if count == 0 or len(mesh) != 84 + count * 50:
        raise ValueError('Invalid binary dummy-knob STL')
    z = [struct.unpack_from('<f', mesh, 84 + i*50 + 12 + j*12 + 8)[0]
         for i in range(count) for j in range(3)]
    if abs(min(z)) > 1e-5 or abs(max(z)-15) > 1e-5:
        raise ValueError('Dummy-knob mesh does not rest on the print plane')
    files = []
    published=None
    if (ROOT.parent/'.git').exists():
        published=set(subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=ROOT.parent).decode('utf-8').split('\0'))
    for base in (ROOT, ROOT.parent/'software', ROOT.parent/'firmware', ROOT.parent/'car-module'):
        for path in sorted(base.rglob('*')):
            if published is not None and path.relative_to(ROOT.parent).as_posix() not in published:
                continue
            if (not path.is_file() or any(p in ('__pycache__', 'backups', '.tooling') for p in path.parts)
                    or path.name in ('REVIEW-MANIFEST.json', 'review-verification.json', 'review-verification-console.txt')
                    or path.suffix in ('.pyc', '.bin', '.elf', '.zip')):
                continue
            files.append(dict(path=path.relative_to(ROOT.parent).as_posix(),
                              sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    result = dict(status='VERIFIED_EVIDENCE_INTEGRITY_ONLY', boards=boards,
        camera_browser_evidence=browser_status,
        stage_complete=False, fabrication_released=False, energized_operation_authorized=False,
        physical_qualification_complete=False, dummy_knob_z_mm=[min(z), max(z)],
        firmware_compilation_source_matches=True,
        remaining=['Analog accuracy/return-path and actual component-body review',
                   'Qualified isolated power and accidental-contact input protection',
                   'Load total-current/power limits, SOA, thermal/fan monitors and power routing',
                   'Fault-latch supply-ramp, timing and component-fault qualification',
                   'Source cutoff and independent sensing', 'Scope/generator and clamp hardware',
                   'Physical fit, calibration and hardware qualification'])
    (ROOT/'review-verification.json').write_text(json.dumps(result, indent=2))
    (ROOT/'REVIEW-MANIFEST.json').write_text(json.dumps(dict(
        purpose='DEVELOPMENT_REVIEW_ONLY', stage_complete=False, files=files), indent=2))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
