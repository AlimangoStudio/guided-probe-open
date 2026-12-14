"""Replace audited placeholder geometry with a backed-up load power candidate.

Only explicit high-current routes are generated here; generic 0.2-mm routes
are discarded. Four-terminal shunt sense pins have separate PCB nets.
"""
from pathlib import Path
from datetime import datetime,timezone
import sys,shutil,re,json,argparse
import pcbnew
ROOT=Path(__file__).resolve().parent
from fault_latch_source import load_revision
sys.path.insert(0,str(ROOT.parent/'stage-D'))
import kicad_generate as gen
from native_libraries import balanced


def main():
    folder=ROOT/'electronics/load_cc';path=folder/'load_cc.kicad_pcb'
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--replace-existing-candidate',action='store_true');args=parser.parse_args()
    if 'INDEPENDENT_MONITOR_KELVIN_HARNESS' in path.read_text() and not args.replace_existing_candidate:raise ValueError('Candidate already exists; inspect before rebuilding')
    backup=ROOT/'backups'/('load-before-power-layout-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    backup.mkdir()
    for suffix in ('kicad_sch','kicad_pcb','kicad_pro'):shutil.copy2(folder/('load_cc.'+suffix),backup)
    p=load_revision();original=gen.pads
    def pads(part):
        if part.ref=='J1':return [(1,0,0,3.4,3.4,True),(2,5,0,3.4,3.4,True)]
        if part.package=='SHUNT4':return [(1,12.7,-1.59,3,3,True),(2,-12.7,-1.59,3,3,True),
                                        (3,12.7,1.59,2.4,2.4,True),(4,-12.7,1.59,2.4,2.4,True)]
        return original(part)
    gen.pads=pads;root=gen.schematic('load_cc',p,folder);gen.layout('load_cc',p,dict(width=140,depth=90),folder,root);gen.pads=original
    sch=folder/'load_cc.kicad_sch';text=sch.read_text()
    start=text.index('(symbol "GP:U3_VSSOP8"');old=balanced(text,start);lines=old.splitlines()
    for i,line in enumerate(lines):
        if '(pin passive line' not in line:continue
        pin=int(re.search(r'\(number "(\d+)"',line)[1])
        kind='power_in' if pin in (4,8) else 'open_collector' if pin in (1,7) else 'input'
        lines[i]=line.replace('(pin passive line',f'(pin {kind} line')
    text=text[:start]+'\n'.join(lines)+text[start+len(old):];sch.write_text(text)
    text=path.read_text()
    while '(segment' in text:
        start=text.index('(segment');chunk=balanced(text,start);text=text[:start]+text[start+len(chunk):]
    path.write_text(text);board=pcbnew.LoadBoard(str(path));board.SetCopperLayerCount(4)
    fps={f.GetReference():f for f in board.GetFootprints()}
    for fp in fps.values():
        if fp.GetReference() in ('J1','Q1','Q2','R11','R12'):
            fp.SetAttributes(pcbnew.FP_THROUGH_HOLE)
            for pad in fp.Pads():
                drill=1.3 if fp.GetReference()=='J1' else 1.8 if fp.GetReference().startswith('Q') else 1.2
                pad.SetDrillSize(pcbnew.VECTOR2I(pcbnew.FromMM(drill),pcbnew.FromMM(drill)))
    def route(net,points,width,layer):
        code=board.FindNet(net).GetNetCode()
        for a,b in zip(points,points[1:]):
            track=pcbnew.PCB_TRACK(board);track.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(a[0]),pcbnew.FromMM(a[1])))
            track.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(b[0]),pcbnew.FromMM(b[1])))
            track.SetWidth(pcbnew.FromMM(width));track.SetLayer(layer);track.SetNetCode(code);board.Add(track)
    # 5-A trunk and two <=2.5-A source branches; no signal router determines
    # these widths. Thickness/thermal/SOA qualification is still required.
    route('LOAD_DRAIN',[(8,28),(8,8),(65,8),(65,15)],4,pcbnew.B_Cu)
    route('LOAD_DRAIN',[(30,8),(30,15)],4,pcbnew.B_Cu)
    route('SHUNT_A',[(35.45,15),(35.45,23),(42.7,23),(42.7,29.41)],3,pcbnew.B_Cu)
    route('SHUNT_B',[(70.45,15),(70.45,23),(77.7,23),(77.7,29.41)],3,pcbnew.B_Cu)
    # Voltage sense is a high-impedance spur, separate from the power trunk.
    route('LOAD_DRAIN',[(65,15),(65,3),(116,3),(116,22.16),(120,22.16)],.2,pcbnew.F_Cu)
    for layer in (pcbnew.B_Cu,pcbnew.In1_Cu):
        zone=pcbnew.ZONE(board);zone.SetLayer(layer);zone.SetNetCode(board.FindNet('POWER_0').GetNetCode())
        zone.SetLocalClearance(pcbnew.FromMM(.3));zone.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        outline=zone.Outline();outline.NewOutline()
        for x,y in ((1,1),(139,1),(139,89),(1,89)):outline.Append(pcbnew.FromMM(x),pcbnew.FromMM(y))
        board.Add(zone)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones());pcbnew.SaveBoard(str(path),board)
    (folder/'connectivity.json').write_text(json.dumps([dict(ref=x.ref,value=x.value,pins=x.pins,mpn=x.mpn) for x in p],indent=2))
    print('Power geometry/harness candidate saved; backup:',backup.name)


if __name__=='__main__':main()
