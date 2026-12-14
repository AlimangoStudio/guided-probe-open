"""Derive connectivity evidence from native schematics, not stale routing counters."""
from pathlib import Path
import subprocess,json,hashlib,xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parent
CLI=ROOT.parent/'.tooling/kicad/bin/kicad-cli.exe'

def main():
    summary=json.loads((ROOT/'native-checks/summary.json').read_text());netlists={};checks=[]
    for board in ('controller','meter_adc','load_cc','isolation_signal'):
        folder=ROOT/'electronics'/board;out=folder/(board+'_native.net.xml')
        source=folder/(board+'.kicad_sch')
        subprocess.run([str(CLI),'sch','export','netlist',str(source),'--format','kicadxml','--output',str(out)],check=True,capture_output=True)
        root=ET.parse(out).getroot();components={}
        for c in root.findall('./components/comp'):
            components[c.attrib['ref']]={'value':c.findtext('value'),'footprint':c.findtext('footprint'),'pins':{}}
        for net in root.findall('./nets/net'):
            for node in net.findall('node'):components[node.attrib['ref']]['pins'][node.attrib['pin']]=net.attrib['name']
        netlists[board]={'source':'NATIVE_KICAD_XML_EXPORT','schematic_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'components':components}
        erc=next(r for r in summary if r['board']==board and r['check']=='erc')
        drc=next(r for r in summary if r['board']==board and r['check']=='drc')
        checks.append({'board':board,'KiCad_ERC_DRC_run':True,'native_ERC_pass':erc['exit_code']==0,'native_DRC_pass':drc['exit_code']==0,
                       'unconnected_items':drc['unconnected'],'reported_other_violations':drc['violations'],
                       'schematic_parity_violations':drc['schematic_parity_violations'],
                       'routing_status':'INCOMPLETE_NOT_RELEASED' if drc['exit_code'] else 'NATIVE_DRC_ONLY_NOT_SAFETY_QUALIFIED',
                       'precision_return_review_complete':False,'fabrication_released':False})
    (ROOT/'electronics/connectivity.json').write_text(json.dumps(netlists,indent=2))
    (ROOT/'electronics/layout-checks.json').write_text(json.dumps(checks,indent=2))
    print('Native-derived connectivity and final routing status synchronized.')

if __name__=='__main__':main()
