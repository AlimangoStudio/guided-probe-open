"""Native isolation-board geometry checks; never confer an insulation rating."""
from pathlib import Path
import json,hashlib,unittest
import pcbnew
ROOT=Path(__file__).resolve().parent


class IsolationLayoutTests(unittest.TestCase):
    def test_current_native_checks_are_clean(self):
        folder=ROOT/'electronics/isolation_signal'
        for row in json.loads((ROOT/'native-checks/isolation_signal/summary.json').read_text()):
            suffix='kicad_sch' if row['check']=='erc' else 'kicad_pcb'
            self.assertEqual(row['input_sha256'],hashlib.sha256((folder/('isolation_signal.'+suffix)).read_bytes()).hexdigest())
            self.assertEqual(row['exit_code'],0);self.assertFalse(row['violations'])
            self.assertEqual(row['unconnected_items'],0);self.assertEqual(row['parity_violations'],0)

    def test_copper_and_split_planes_do_not_bridge_the_nominal_strip(self):
        board=pcbnew.LoadBoard(str(ROOT/'electronics/isolation_signal/isolation_signal.kicad_pcb'))
        self.assertEqual(board.GetCopperLayerCount(),4)
        for fp in board.GetFootprints():
            for pad in fp.Pads():
                if not pad.GetNetCode():continue
                box=pad.GetBoundingBox()
                self.assertTrue(pcbnew.ToMM(box.GetRight())<=50.10001 or pcbnew.ToMM(box.GetLeft())>=57.89999)
        for item in board.GetTracks():
            if isinstance(item,pcbnew.PCB_VIA):
                x=pcbnew.ToMM(item.GetPosition().x);radius=pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu))/2
                low,high=x-radius,x+radius
            else:
                radius=pcbnew.ToMM(item.GetWidth())/2
                low=min(pcbnew.ToMM(item.GetStart().x),pcbnew.ToMM(item.GetEnd().x))-radius
                high=max(pcbnew.ToMM(item.GetStart().x),pcbnew.ToMM(item.GetEnd().x))+radius
            self.assertTrue(high<=50.10001 or low>=57.89999,item.GetNetname())
        self.assertEqual(len(list(board.Zones())),4)
        for zone in board.Zones():
            for i in range(zone.Outline().OutlineCount()):
                line=zone.Outline().Outline(i)
                xs=[pcbnew.ToMM(line.CPoint(j).x) for j in range(line.PointCount())]
                self.assertTrue(max(xs)<=50.10001 or min(xs)>=57.89999)


if __name__=='__main__':unittest.main()
