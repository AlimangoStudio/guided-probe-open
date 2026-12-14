"""Create a four-layer ADC placement candidate; no routing/fabrication release.

TI ADS1262 SBAS661C sections 11/12 motivate a dedicated ground layer and
short bypass loops. The 2.5-mm terminal-distance target is our provisional
placement screen, not a TI limit or measured electrical performance.
"""
from pathlib import Path
import hashlib
import json
import shutil
import sys
import pcbnew

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent/'stage-D'))
from native_libraries import balanced


def main():
    folder = ROOT/'electronics/meter_adc_four_layer'
    if folder.exists():
        raise RuntimeError('Inspect existing placement candidate before regenerating')
    original = ROOT.parent/'stage-D/electronics/meter_adc'
    shutil.copytree(original, folder)
    for suffix in ('kicad_pcb', 'kicad_sch', 'kicad_pro'):
        (folder/('meter_adc.'+suffix)).rename(folder/('meter_adc_four_layer.'+suffix))
    path = folder/'meter_adc_four_layer.kicad_pcb'
    text = path.read_text()
    for marker in ('(segment', '(via', '(zone'):
        while marker in text:
            start = text.index(marker)
            chunk = balanced(text, start)
            text = text[:start]+text[start+len(chunk):]
    path.write_text(text)
    board = pcbnew.LoadBoard(str(path))
    board.SetCopperLayerCount(4)
    footprints = {f.GetReference(): f for f in board.GetFootprints()}
    placements = {'C4': (58, 37.025, 180), 'C5': (54, 37.025, 180),
                  'C6': (70, 39.625, 0), 'C3': (70, 42, 0)}
    for ref, (x, y, angle) in placements.items():
        fp = footprints[ref]
        fp.SetOrientationDegrees(angle)
        fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
    ground = board.FindNet('/METER_0').GetNetCode()
    zone = pcbnew.ZONE(board)
    zone.SetLayer(pcbnew.In1_Cu)
    zone.SetNetCode(ground)
    zone.SetLocalClearance(pcbnew.FromMM(.22))
    zone.SetThermalReliefGap(pcbnew.FromMM(.25))
    zone.SetThermalReliefSpokeWidth(pcbnew.FromMM(.25))
    zone.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    outline = zone.Outline()
    outline.NewOutline()
    for x, y in ((1,1), (99,1), (99,79), (1,79)):
        outline.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    board.Add(zone)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(path), board)
    distances = []
    for pin, ref in (('6','C4'), ('19','C6'), ('17','C3')):
        adc = next(p for p in footprints['U1'].Pads() if p.GetNumber()==pin)
        cap = next(p for p in footprints[ref].Pads() if p.GetNumber()=='1')
        a, b = adc.GetPosition(), cap.GetPosition()
        distance = ((pcbnew.ToMM(a.x-b.x))**2+(pcbnew.ToMM(a.y-b.y))**2)**.5
        if adc.GetNetCode()!=cap.GetNetCode():
            raise RuntimeError('Bypass signal terminal changed net')
        distances.append(dict(adc_pin=pin, capacitor=ref, terminal_distance_mm=distance,
                              draft_target_mm=2.5, draft_target_met=distance<=2.5))
    report = dict(status='FOUR_LAYER_PLACEMENT_CANDIDATE_UNROUTED',
        datasheet='https://www.ti.com/lit/ds/symlink/ads1262.pdf', sections=['11.1','12.1'],
        source_baseline_sha256=hashlib.sha256((original/'meter_adc.kicad_pcb').read_bytes()).hexdigest(),
        input_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        copper_layers=4, dedicated_ground_layer='In1.Cu', ground_net='/METER_0',
        schematic_changed=False, moved_capacitors=placements, bypass_distances=distances,
        ground_connections_complete=False, precision_analog_review_complete=False,
        fabrication_released=False, energized_operation_authorized=False)
    (folder/'placement-review.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__=='__main__':
    main()
