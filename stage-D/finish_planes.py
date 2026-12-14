"""Add development ground returns; native DRC and analog review remain required."""
from pathlib import Path
import pcbnew,json,re
from native_libraries import balanced
ROOT=Path(__file__).resolve().parent

def main():
    for name,netname,w,h in (('controller','CTRL_0',140,100),('meter_adc','METER_0',100,80)):
        path=ROOT/'electronics'/name/(name+'.kicad_pcb');board=pcbnew.LoadBoard(str(path))
        code=board.FindNet(netname).GetNetCode()
        for layer in (pcbnew.F_Cu,pcbnew.B_Cu):
            zone=pcbnew.ZONE(board);zone.SetLayer(layer);zone.SetNetCode(code)
            zone.SetLocalClearance(pcbnew.FromMM(.22));zone.SetThermalReliefGap(pcbnew.FromMM(.25));zone.SetThermalReliefSpokeWidth(pcbnew.FromMM(.25))
            zone.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
            outline=zone.Outline();outline.NewOutline()
            for x,y in ((1,1),(w-1,1),(w-1,h-1),(1,h-1)):outline.Append(pcbnew.FromMM(x),pcbnew.FromMM(y))
            board.Add(zone)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(str(path),board)
    # Explicitly declare the externally supplied load-connector rails. No hidden ERC exclusion.
    path=ROOT/'electronics/load_cc/load_cc.kicad_sch';text=path.read_text()
    start=text.index('(symbol "GP:J2_HDR6"');old=balanced(text,start)
    lines=old.splitlines()
    for i,line in enumerate(lines):
        if '(pin passive line' in line and any(f'(number "{n}"' in line for n in (1,2,3,6)):
            lines[i]=line.replace('(pin passive line','(pin power_out line',1)
    text=text[:start]+'\n'.join(lines)+text[start+len(old):];path.write_text(text)
    print('Ground planes filled for two signal boards; external load rails declared. Not an analog/thermal release.')

if __name__=='__main__':main()
