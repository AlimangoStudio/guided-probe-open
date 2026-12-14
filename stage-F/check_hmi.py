"""Read-only native checks of the Stage F HMI; no rule overrides or release."""
from pathlib import Path
import collections
import hashlib
import json
import subprocess
import argparse

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--board', choices=('hmi_interface', 'meter_adc', 'meter_adc_four_layer', 'isolation_signal', 'fault_latch', 'load_cc', 'load_monitor'), default='hmi_interface')
    name = parser.parse_args().board
    folder = ROOT / 'electronics' / name
    out = ROOT / 'native-checks' / name
    out.mkdir(parents=True, exist_ok=True)
    cli = ROOT.parent / '.tooling/kicad/bin/kicad-cli.exe'
    results = []
    for mode, check, suffix in (('sch', 'erc', 'kicad_sch'), ('pcb', 'drc', 'kicad_pcb')):
        source = folder / (name + '.' + suffix)
        report = out / (check + '.json')
        command = [str(cli), mode, check, str(source), '--format', 'json',
                   '--output', str(report), '--exit-code-violations']
        if check == 'drc':
            command.append('--schematic-parity')
        # Remove stale reports so a tool failure cannot look like a fresh result.
        report.unlink(missing_ok=True)
        run = subprocess.run(command, capture_output=True, text=True, timeout=120)
        (out / (check + '.log')).write_text(run.stdout + run.stderr)
        data = json.loads(report.read_text()) if report.exists() else {}
        violations = data.get('violations', []) + [v for sheet in data.get('sheets', []) for v in sheet['violations']]
        results.append(dict(check=check, exit_code=run.returncode, report_created=report.exists(),
            input_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
            violations=dict(collections.Counter(v['type'] for v in violations)),
            unconnected_items=len(data.get('unconnected_items', [])),
            parity_violations=len(data.get('schematic_parity', [])),
            ignored_checks=data.get('ignored_checks', []), fabrication_released=False))
    (out / 'summary.json').write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))
    return int(any(r['exit_code'] or not r['report_created'] for r in results))


if __name__ == '__main__':
    raise SystemExit(main())
