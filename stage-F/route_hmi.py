"""Route a development copy of the two-encoder control-side HMI.

Preserves Stage E. Native ERC/DRC, not router counters, establish connectivity.
No energy, STOP or independent safety-chain signals are routed on this board.
"""
from pathlib import Path
import json
import math
import argparse
import shutil
import sys
import pcbnew

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'stage-D'))
from native_libraries import balanced
import route_development as grid


class HmiRouter(grid.Router):
    def __init__(self, board, width, height):
        super().__init__(board, width, height)
        self.holes = []
        for footprint in board.GetFootprints():
            for pad in footprint.Pads():
                drill = pad.GetDrillSize()
                if max(drill.x, drill.y):
                    position = pad.GetPosition()
                    self.holes.append((pcbnew.ToMM(position.x), pcbnew.ToMM(position.y),
                                       pcbnew.ToMM(max(drill.x, drill.y)) / 2))

    def via_free(self, node, net):
        x, y = node[0] * grid.GRID, node[1] * grid.GRID
        # Drill spacing applies even between items on the SAME net.
        if any(math.hypot(x-hx, y-hy) < radius + grid.VIA_DRILL/2 + .25 + .05
               for hx, hy, radius in self.holes):
            return False
        return super().via_free(node, net)

    def commit(self, route, a, b, net):
        super().commit(route, a, b, net)
        for first, second in zip(route, route[1:]):
            if first[2] != second[2]:
                self.holes.append((first[0]*grid.GRID, first[1]*grid.GRID, grid.VIA_DRILL/2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reroute', action='store_true', help='Back up and reroute the existing Stage F board')
    args = parser.parse_args()
    folder = ROOT / 'electronics/hmi_interface'
    if folder.exists():
        if not args.reroute:
            raise RuntimeError('Existing Stage F HMI: inspect it before rerouting')
        from datetime import datetime, timezone
        backup = ROOT / 'backups' / ('hmi-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
        shutil.copytree(folder, backup)
    else:
        shutil.copytree(ROOT.parent / 'stage-E/electronics/hmi_interface', folder)
    path = folder / 'hmi_interface.kicad_pcb'
    text = path.read_text()
    for marker in ('(segment', '(via', '(zone'):
        while marker in text:
            start = text.index(marker)
            chunk = balanced(text, start)
            text = text[:start] + text[start + len(chunk):]
    path.write_text(text)
    board = pcbnew.LoadBoard(str(path))
    grid.WIDTH = .2
    router = HmiRouter(board, 80, 70)
    # Explicit schematic no-connect pads remain obstacles, never routing targets.
    router.pads = [p for p in router.pads if not board.FindNet(p['net']).GetNetname().startswith('unconnected-')]
    result = router.run()
    pcbnew.SaveBoard(str(path), board)
    (folder / 'routing-attempt.json').write_text(json.dumps(result, indent=2))
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
