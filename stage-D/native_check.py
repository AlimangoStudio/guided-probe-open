"""Capture complete native reports; never turn failures into a release."""
from pathlib import Path
import subprocess,json,collections,hashlib
ROOT=Path(__file__).resolve().parent
CLI=ROOT.parent/'.tooling/kicad/bin/kicad-cli.exe'

def main():
    out=ROOT/'native-checks';out.mkdir(exist_ok=True);summary=[]
    for board in ('controller','meter_adc','load_cc','isolation_signal'):
        for mode,ext,check in (('sch','kicad_sch','erc'),('pcb','kicad_pcb','drc')):
            report=out/f'{board}_{check}.json'
            cmd=[str(CLI),mode,check,str(ROOT/'electronics'/board/f'{board}.{ext}'),'--format','json','--output',str(report),'--exit-code-violations']
            if check=='drc':cmd.append('--schematic-parity')
            result=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
            (out/f'{board}_{check}.log').write_text(result.stdout+result.stderr)
            data=json.loads(report.read_text()) if report.exists() else {}
            violations=data.get('violations',[])+[v for s in data.get('sheets',[]) for v in s['violations']]
            summary.append({'board':board,'check':check,'tool':'KiCad 10.0.8','exit_code':result.returncode,
                            'input_sha256':hashlib.sha256((ROOT/'electronics'/board/f'{board}.{ext}').read_bytes()).hexdigest(),
                            'violations':dict(collections.Counter(v['type'] for v in violations)),
                            'unconnected':len(data.get('unconnected_items',[])),
                            'schematic_parity_violations':len(data.get('schematic_parity',[])),
                            'fabrication_released':False})
    (out/'summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
    return 1 if any(row['exit_code']!=0 for row in summary) else 0

if __name__=='__main__':raise SystemExit(main())
