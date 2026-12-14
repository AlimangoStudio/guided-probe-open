"""Preserve routed monitor copper; add a dedicated internal ground layer."""
from pathlib import Path
import pcbnew
ROOT=Path(__file__).resolve().parent


def main():
    path=ROOT/'electronics/load_monitor/load_monitor.kicad_pcb'
    board=pcbnew.LoadBoard(str(path))
    if board.GetCopperLayerCount()!=2:raise ValueError('Expected initial two-layer candidate')
    board.SetCopperLayerCount(4)
    zone=pcbnew.ZONE(board);zone.SetLayer(pcbnew.In1_Cu)
    zone.SetNetCode(board.FindNet('/POWER_0').GetNetCode());zone.SetLocalClearance(pcbnew.FromMM(.22))
    zone.SetThermalReliefGap(pcbnew.FromMM(.25));zone.SetThermalReliefSpokeWidth(pcbnew.FromMM(.25))
    zone.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    outline=zone.Outline();outline.NewOutline()
    for x,y in ((1,1),(99,1),(99,79),(1,79)):outline.Append(pcbnew.FromMM(x),pcbnew.FromMM(y))
    board.Add(zone);pcbnew.ZONE_FILLER(board).Fill(board.Zones());pcbnew.SaveBoard(str(path),board)
    print('Internal ground plane added; retain source-hashed native checks.')


if __name__=='__main__':main()
