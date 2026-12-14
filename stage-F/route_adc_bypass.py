"""Local ADC bypass loops only; the remaining board is deliberately unrouted."""
from pathlib import Path
import hashlib
import json
import shutil
import pcbnew

ROOT = Path(__file__).resolve().parent


def main():
    folder = ROOT/'electronics/meter_adc_four_layer'
    path = folder/'meter_adc_four_layer.kicad_pcb'
    review = json.loads((folder/'placement-review.json').read_text())
    if hashlib.sha256(path.read_bytes()).hexdigest() != review['input_sha256']:
        raise RuntimeError('Placement changed: inspect before routing bypass loops')
    backup = ROOT/'backups/adc-four-layer-before-bypass.kicad_pcb'
    backup.parent.mkdir(exist_ok=True)
    if backup.exists():
        raise RuntimeError('Bypass backup already exists: inspect before reapplying')
    shutil.copy2(path, backup)
    board = pcbnew.LoadBoard(str(path))
    footprints = {f.GetReference(): f for f in board.GetFootprints()}
    c4 = footprints['C4']
    c4.SetOrientationDegrees(270)
    c4.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(58.6), pcbnew.FromMM(37.35)))
    c4.Reference().SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(56), pcbnew.FromMM(34.5)))
    footprints['C3'].Reference().SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(73.5), pcbnew.FromMM(43.5)))

    def pad(ref, pin):
        return next(p for p in footprints[ref].Pads() if p.GetNumber()==pin)

    def xy(p):
        v = p.GetPosition()
        return pcbnew.ToMM(v.x), pcbnew.ToMM(v.y)

    def route(net, points):
        for a,b in zip(points,points[1:]):
            track = pcbnew.PCB_TRACK(board)
            track.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(a[0]),pcbnew.FromMM(a[1])))
            track.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(b[0]),pcbnew.FromMM(b[1])))
            track.SetLayer(pcbnew.F_Cu)
            track.SetWidth(pcbnew.FromMM(.2))
            track.SetNetCode(net)
            board.Add(track)

    loops = []
    for pin, ref, terminal, escape in (('6','C4','1',59.7), ('7','C4','2',59.7),
                                      ('19','C6','1',68.6), ('17','C3','1',68.6)):
        adc, cap = pad('U1',pin), pad(ref,terminal)
        if adc.GetNetCode()!=cap.GetNetCode():
            raise RuntimeError('Bypass route endpoints belong to different nets')
        a,b = xy(adc),xy(cap)
        points = [a,(escape,a[1]),b]
        route(adc.GetNetCode(),points)
        loops.append(dict(adc_pin=pin,capacitor=ref,terminal=terminal,path_mm=points))
    for ref,y in (('C6',39.625),('C3',42)):
        p = pad(ref,'2')
        if p.GetNetname()!='/METER_0':
            raise RuntimeError('Bypass ground net changed')
        route(p.GetNetCode(),[xy(p),(72.3,y)])
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(72.3),pcbnew.FromMM(y)))
        via.SetWidth(pcbnew.FromMM(.6))
        via.SetDrill(pcbnew.FromMM(.3))
        via.SetLayerPair(pcbnew.F_Cu,pcbnew.B_Cu)
        via.SetNetCode(p.GetNetCode())
        board.Add(via)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(path),board)
    review['input_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    review['moved_capacitors']['C4']=[58.6,37.35,270]
    for item in review['bypass_distances']:
        a,b=xy(pad('U1',item['adc_pin'])),xy(pad(item['capacitor'],'1'))
        item['terminal_distance_mm']=((a[0]-b[0])**2+(a[1]-b[1])**2)**.5
        item['draft_target_met']=item['terminal_distance_mm']<=item['draft_target_mm']
    review['local_bypass_routes']=loops
    review['status']='FOUR_LAYER_LOCAL_BYPASS_ROUTED_REMAINDER_UNROUTED'
    (folder/'placement-review.json').write_text(json.dumps(review,indent=2))
    print('Local bypass paths added; native checks required; remaining routing incomplete.')


if __name__=='__main__':
    main()
