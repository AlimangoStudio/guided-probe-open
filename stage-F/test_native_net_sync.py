"""Regression for stranded planes/tracks after native '/' net-name export."""
import unittest
import pcbnew
from prepare_native_board import synchronize_copper_nets


class NativeNetSyncTests(unittest.TestCase):
    def test_track_via_and_zone_names_follow_pads_without_touching_other_nets(self):
        board=pcbnew.BOARD();nets={}
        for name in ('POWER_0','/POWER_0','OTHER'):
            nets[name]=pcbnew.NETINFO_ITEM(board,name);board.Add(nets[name])
        track=pcbnew.PCB_TRACK(board);track.SetNet(nets['POWER_0']);board.Add(track)
        via=pcbnew.PCB_VIA(board);via.SetNet(nets['POWER_0']);board.Add(via)
        zone=pcbnew.ZONE(board);zone.SetNet(nets['POWER_0']);board.Add(zone)
        other=pcbnew.PCB_TRACK(board);other.SetNet(nets['OTHER']);board.Add(other)
        synchronize_copper_nets(board,{'POWER_0':'/POWER_0'})
        for item in (track,via,zone):self.assertEqual(item.GetNetname(),'/POWER_0')
        self.assertEqual(other.GetNetname(),'OTHER')


if __name__=='__main__':unittest.main()
