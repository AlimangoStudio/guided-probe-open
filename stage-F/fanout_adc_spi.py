"""Stagger ADC SPI escapes to avoid blocking adjacent package terminals."""
from pathlib import Path
import pcbnew
ROOT=Path(__file__).resolve().parent


def main():
    path=ROOT/'electronics/meter_adc_four_layer/meter_adc_four_layer.kicad_pcb'
    board=pcbnew.LoadBoard(str(path));fp=next(f for f in board.GetFootprints() if f.GetReference()=='U1')
    routes={'11':[(61.9,40.275),(63.25,40.3)],'12':[(62.5,40.925)],
            '13':[(61.9,41.575),(62.5,41.925)],'14':[(61.8,42.225),(61.8,43.125),(63.5,43.125)]}
    for pin,points in routes.items():
        pad=next(p for p in fp.Pads() if p.GetNumber()==pin)
        p=pad.GetPosition();points=[(pcbnew.ToMM(p.x),pcbnew.ToMM(p.y))]+points
        for a,b in zip(points,points[1:]):
            track=pcbnew.PCB_TRACK(board);track.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(a[0]),pcbnew.FromMM(a[1])))
            track.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(b[0]),pcbnew.FromMM(b[1])));track.SetWidth(pcbnew.FromMM(.2));track.SetLayer(pcbnew.F_Cu);track.SetNetCode(pad.GetNetCode());board.Add(track)
        x,y=points[-1];via=pcbnew.PCB_VIA(board);via.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x),pcbnew.FromMM(y)))
        via.SetWidth(pcbnew.FromMM(.6));via.SetDrill(pcbnew.FromMM(.3));via.SetLayerPair(pcbnew.F_Cu,pcbnew.B_Cu);via.SetNetCode(pad.GetNetCode());board.Add(via)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones());pcbnew.SaveBoard(str(path),board)
    print('Staggered four SPI escapes; native DRC required.')


if __name__=='__main__':main()
