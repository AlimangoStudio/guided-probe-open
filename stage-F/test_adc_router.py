"""Regression checks for bounded searches and the actual route-start layer."""
import unittest
import pcbnew
from route_adc_signals import AdcRouter,grid


class AdcRouterTests(unittest.TestCase):
    def test_blocked_goal_does_not_expand_the_entire_board(self):
        router=AdcRouter(pcbnew.BOARD())
        router.free=lambda node,net:node[:2]==(40,40)
        def must_not_search(*args):raise AssertionError('Expanded an unreachable goal')
        router.via_free=must_not_search
        self.assertIsNone(router.search_pair(dict(x=40*grid.GRID,y=40*grid.GRID,layers=(0,)),
            dict(x=80*grid.GRID,y=80*grid.GRID,layers=(0,)),1))

    def test_off_grid_back_layer_start_never_creates_a_front_stub(self):
        board=pcbnew.BOARD();router=AdcRouter(board)
        x,y=40*grid.GRID,40*grid.GRID
        router.commit_pair([(40,40,1),(41,40,1)],dict(x=x+.01,y=y,layers=(1,)),
            dict(x=x+grid.GRID,y=y,layers=(1,)),0)
        self.assertGreater(len(list(board.GetTracks())),0)
        self.assertTrue(all(track.GetLayer()==pcbnew.B_Cu for track in board.GetTracks()))


if __name__=='__main__':unittest.main()
