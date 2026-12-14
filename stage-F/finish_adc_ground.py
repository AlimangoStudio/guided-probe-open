"""Attach ADC-board ground terminals locally to the dedicated ground plane."""
from pathlib import Path
from datetime import datetime, timezone
import shutil
import json
import hashlib
import pcbnew

ROOT=Path(__file__).resolve().parent


def main():
    folder=ROOT/'electronics/meter_adc_four_layer'
    path=folder/'meter_adc_four_layer.kicad_pcb'
    board=pcbnew.LoadBoard(str(path))
    backup=ROOT/'backups'/('adc-ground-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.kicad_pcb')
    shutil.copy2(path,backup)
    sites=[]
    for fp in board.GetFootprints():
        ref=fp.GetReference()
        for pad in fp.Pads():
            if pad.GetNetname()!='/METER_0' or pad.GetAttribute()!=pcbnew.PAD_ATTRIB_SMD or ref in ('C3','C6'):
                continue
            pos=pad.GetPosition();x,y=pcbnew.ToMM(pos.x),pcbnew.ToMM(pos.y)
            if ref=='U1':vx=x+1.6 if x<64 else x-1.6
            elif ref=='U2' or (ref=='R13' and pad.GetNumber()=='1'):vx=x-1.4
            else:vx=x+1.4
            via=pcbnew.PCB_VIA(board)
            via.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(vx),pcbnew.FromMM(y)))
            via.SetWidth(pcbnew.FromMM(.6));via.SetDrill(pcbnew.FromMM(.3))
            via.SetLayerPair(pcbnew.F_Cu,pcbnew.B_Cu);via.SetNetCode(pad.GetNetCode());board.Add(via)
            track=pcbnew.PCB_TRACK(board);track.SetStart(pos);track.SetEnd(via.GetPosition())
            track.SetLayer(pcbnew.F_Cu);track.SetWidth(pcbnew.FromMM(.2));track.SetNetCode(pad.GetNetCode());board.Add(track)
            sites.append(dict(pad=ref+'.'+pad.GetNumber(),via_mm=[vx,y]))
    pcbnew.ZONE_FILLER(board).Fill(board.Zones());pcbnew.SaveBoard(str(path),board)
    report=dict(input_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),sites=sites,
                native_checks_required=True,component_body_clearance_qualified=False,fabrication_released=False)
    (folder/'ground-attachment-review.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
