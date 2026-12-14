"""Remove unused fanout vias and run authoritative native controller checks."""
from pathlib import Path
import sys,json,subprocess,hashlib
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-D'));from native_libraries import balanced

def main():
    folder=ROOT/'electronics/controller';path=folder/'controller.kicad_pcb'
    prior=json.loads((folder/'drc.json').read_text());text=path.read_text()
    remove={item['uuid'] for v in prior['violations'] if v['type']=='via_dangling' for item in v['items']}
    for ident in remove:
        marker=text.find(ident)
        if marker<0:continue
        start=text.rfind('(via',0,marker);chunk=balanced(text,start)
        assert ident in chunk;text=text[:start]+text[start+len(chunk):]
    text=text.replace('controller D-dev NOT FOR FABRICATION','controller F-dev NOT FOR FABRICATION');path.write_text(text)
    cli=ROOT.parent/'.tooling/kicad/bin/kicad-cli.exe';out=ROOT/'native-checks';out.mkdir(exist_ok=True);results=[]
    for mode,check,source in (('sch','erc',folder/'controller.kicad_sch'),('pcb','drc',path)):
        report=out/('controller_'+check+'.json');cmd=[str(cli),mode,check,str(source),'--format','json','--output',str(report),'--exit-code-violations']
        if mode=='pcb':cmd.append('--schematic-parity')
        result=subprocess.run(cmd,capture_output=True,text=True);(out/('controller_'+check+'.log')).write_text(result.stdout+result.stderr)
        d=json.loads(report.read_text());v=d.get('violations',[])+[v for sheet in d.get('sheets',[]) for v in sheet['violations']]
        results.append({'board':'controller','check':check,'exit_code':result.returncode,'violations':len(v),'unconnected':len(d.get('unconnected_items',[])),
                        'schematic_parity':len(d.get('schematic_parity',[])),'input_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
                        'fabrication_released':False,'component_body_RF_and_system_safety_review_complete':False})
    (out/'summary.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2));return 1 if any(r['exit_code'] for r in results) else 0

if __name__=='__main__':raise SystemExit(main())
