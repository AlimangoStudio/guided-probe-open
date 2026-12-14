"""Power/ground attachments first, then barrier-constrained digital routing."""
from pathlib import Path
from datetime import datetime,timezone
import shutil,json,sys
import pcbnew
from route_adc_signals import AdcRouter,grid
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-D'))
from native_libraries import balanced


class IsoRouter(AdcRouter):
    def __init__(self,board,path):
        super().__init__(board);self.nx=int(110/grid.GRID)+1;self.ny=int(90/grid.GRID)+1
        self.path=path;self.routing_layers=(0,1);self.sides={}
        for net in board.GetNetsByNetcode().values():
            name=net.GetNetname()
            if name.startswith('/CTRL_') or name.endswith('_C'):self.sides[net.GetNetCode()]='CTRL'
            elif name.startswith('/METER_') or name.endswith('_M'):self.sides[net.GetNetCode()]='METER'

    def free(self,node,net):
        x=node[0]*grid.GRID
        if self.sides[net]=='CTRL' and x+grid.WIDTH/2>50.1:return False
        if self.sides[net]=='METER' and x-grid.WIDTH/2<57.9:return False
        return super().free(node,net)

    def via_free(self,node,net):
        x=node[0]*grid.GRID
        if self.sides[net]=='CTRL' and x+grid.VIA_D/2>50.1:return False
        if self.sides[net]=='METER' and x-grid.VIA_D/2<57.9:return False
        return super().via_free(node,net)

    def search(self,a,b,net):
        aa=dict(a,layers=(0,1) if a['through'] else (0,));bb=dict(b,layers=(0,1) if b['through'] else (0,))
        route=self.search_pair(aa,bb,net)
        if route:return route
        # The generic tree router expects routes oriented a -> b.
        reverse=self.search_pair(bb,aa,net)
        return reverse[::-1] if reverse else None

    def commit(self,route,a,b,net):
        self.commit_pair(route,a,b,net);pcbnew.SaveBoard(str(self.path),self.board)
        print(a['ref']+'.'+a['pin'],'to',b['ref']+'.'+b['pin'],'routed',flush=True)


def main():
    folder=ROOT/'electronics/isolation_signal';path=folder/'isolation_signal.kicad_pcb'
    shutil.copy2(path,ROOT/'backups'/('isolation-before-power-first-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.kicad_pcb'))
    text=(ROOT.parent/'stage-D/electronics/isolation_signal/isolation_signal.kicad_pcb').read_text()
    for marker in ('(segment','(via','(zone'):
        while marker in text:
            start=text.index(marker);chunk=balanced(text,start);text=text[:start]+text[start+len(chunk):]
    path.write_text(text);board=pcbnew.LoadBoard(str(path));board.SetCopperLayerCount(4)
    fps={f.GetReference():f for f in board.GetFootprints()}
    for idx,y in ((1,22),(2,58)):
        for side,x,angle in (('C',46.6,180),('M',61.4,0)):
            fp=fps[f'C{idx}{side}1'];fp.SetOrientationDegrees(angle)
            fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x),pcbnew.FromMM(y-4.445)))
    records=[]
    for fp in fps.values():
        ref=fp.GetReference()
        for pad in fp.Pads():
            name=pad.GetNetname()
            if pad.GetAttribute()!=pcbnew.PAD_ATTRIB_SMD or name not in ('/CTRL_0','/CTRL_3V3','/METER_0','/METER_3V3'):continue
            p=pad.GetPosition();x,y=pcbnew.ToMM(p.x),pcbnew.ToMM(p.y)
            if ref.startswith('U'):
                pin=int(pad.GetNumber())
                if pin in (1,16):vx,vy=x,y-1.455
                else:vx,vy=x+(-1.5 if name.startswith('/CTRL_') else 1.5),y
            elif ref.endswith('1') and name.endswith('3V3'):
                vx,vy=x,y-1.455
            else:
                # Via outside the component, away from its other terminal.
                center=pcbnew.ToMM(fp.GetPosition().x);vx,vy=x+(-1.4 if x<center else 1.4),y
            track=pcbnew.PCB_TRACK(board);track.SetStart(p);track.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(vx),pcbnew.FromMM(vy)));track.SetWidth(pcbnew.FromMM(.2));track.SetLayer(pcbnew.F_Cu);track.SetNetCode(pad.GetNetCode());board.Add(track)
            via=pcbnew.PCB_VIA(board);via.SetPosition(track.GetEnd());via.SetWidth(pcbnew.FromMM(.6));via.SetDrill(pcbnew.FromMM(.3));via.SetLayerPair(pcbnew.F_Cu,pcbnew.B_Cu);via.SetNetCode(pad.GetNetCode());board.Add(via)
            records.append(dict(pad=ref+'.'+pad.GetNumber(),net=name,via_mm=[vx,vy]))
    grid.GRID=.25;grid.WIDTH=.2
    router=IsoRouter(board,path)
    router.pads=[p for p in router.pads if p['net'] in router.sides and
        board.FindNet(p['net']).GetNetname() not in ('/CTRL_0','/CTRL_3V3','/METER_0','/METER_3V3')]
    result=router.run()
    for layer,net,left,right in ((pcbnew.In1_Cu,'/CTRL_0',1,50.1),(pcbnew.In1_Cu,'/METER_0',57.9,109),
                               (pcbnew.In2_Cu,'/CTRL_3V3',1,50.1),(pcbnew.In2_Cu,'/METER_3V3',57.9,109)):
        zone=pcbnew.ZONE(board);zone.SetLayer(layer);zone.SetNetCode(board.FindNet(net).GetNetCode());zone.SetLocalClearance(pcbnew.FromMM(.22))
        zone.SetThermalReliefGap(pcbnew.FromMM(.25));zone.SetThermalReliefSpokeWidth(pcbnew.FromMM(.25));zone.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        outline=zone.Outline();outline.NewOutline()
        for x,y in ((left,1),(right,1),(right,89),(left,89)):outline.Append(pcbnew.FromMM(x),pcbnew.FromMM(y))
        board.Add(zone)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones());pcbnew.SaveBoard(str(path),board)
    result.update(nominal_copper_free_strip_x_mm=[50.1,57.9],power_first=True,
                  isolated_power_qualified=False,system_working_voltage_rating=None)
    (folder/'routing-attempt.json').write_text(json.dumps(result,indent=2))
    (folder/'plane-attachments.json').write_text(json.dumps(dict(sites=records,native_checks_required=True,fabrication_released=False),indent=2))
    print(json.dumps(result))


if __name__=='__main__':main()
