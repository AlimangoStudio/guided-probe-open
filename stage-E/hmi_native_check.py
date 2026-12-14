from pathlib import Path
import sys,subprocess,json,hashlib,collections,xml.etree.ElementTree as ET,re
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-D'))
import native_libraries,pcbnew

def main():
    native_libraries.ROOT=ROOT;native_libraries.main()
    cli=ROOT.parent/'.tooling/kicad/bin/kicad-cli.exe';folder=ROOT/'electronics/hmi_interface'
    sch=folder/'hmi_interface.kicad_sch';pcb=folder/'hmi_interface.kicad_pcb';net=folder/'native.net.xml'
    subprocess.run([str(cli),'sch','export','netlist',str(sch),'--format','kicadxml','--output',str(net)],check=True,capture_output=True)
    expected={};rename={}
    for n in ET.parse(net).getroot().findall('./nets/net'):
        name=n.attrib['name']
        if name.startswith('/'):rename[name[1:]]=name
        for node in n.findall('node'):expected[(node.attrib['ref'],node.attrib['pin'])]=name
    text=pcb.read_text();text=re.sub(r'\(net "([^"\n]*)"\)',lambda m:'(net "'+rename.get(m[1],m[1])+'")',text);pcb.write_text(text)
    board=pcbnew.LoadBoard(str(pcb))
    for fp in board.GetFootprints():
        if fp.GetReference().startswith('H'):fp.SetAttributes(fp.GetAttributes()|pcbnew.FP_BOARD_ONLY);continue
        for pad in fp.Pads():
            name=expected.get((fp.GetReference(),pad.GetNumber()))
            if name is None:continue
            info=board.FindNet(name)
            if not info:info=pcbnew.NETINFO_ITEM(board,name);board.Add(info)
            pad.SetNet(info)
    pcbnew.SaveBoard(str(pcb),board)
    out=ROOT/'native-checks';out.mkdir(exist_ok=True);results=[]
    for mode,check,path in (('sch','erc',sch),('pcb','drc',pcb)):
        report=out/(check+'.json');command=[str(cli),mode,check,str(path),'--format','json','--output',str(report),'--exit-code-violations']
        if mode=='pcb':command.append('--schematic-parity')
        result=subprocess.run(command,capture_output=True,text=True);(out/(check+'.log')).write_text(result.stdout+result.stderr)
        d=json.loads(report.read_text());v=d.get('violations',[])+[v for s in d.get('sheets',[]) for v in s['violations']]
        results.append({'check':check,'exit_code':result.returncode,'input_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                        'violations':dict(collections.Counter(v['type'] for v in v)),
                        'unconnected_items':len(d.get('unconnected_items',[])),'parity_violations':len(d.get('schematic_parity',[])),
                        'fabrication_released':False})
    (out/'summary.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
    preview=ROOT/'previews';preview.mkdir(exist_ok=True)
    subprocess.run([str(cli),'sch','export','pdf',str(sch),'--output',str(preview/'hmi_schematic_REVIEW.pdf')],check=True,capture_output=True)
    subprocess.run([str(cli),'pcb','export','svg',str(pcb),'--output',str(preview/'hmi_layout_REVIEW.svg'),'--layers','F.Cu,F.Silkscreen,Edge.Cuts','--mode-single','--fit-page-to-board','--exclude-drawing-sheet'],check=True,capture_output=True)
    return 1 if any(r['exit_code'] for r in results) else 0

if __name__=='__main__':raise SystemExit(main())
