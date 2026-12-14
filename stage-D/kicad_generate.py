"""Generate self-contained component schematics and placed development PCBs.

Only straight local traces that pass the conservative geometric clearance screen
are added. Unrouted nets are explicitly counted. NOT a KiCad ERC/DRC replacement.
No Gerber/drill/position/manufacturing exports are produced.
"""
from pathlib import Path
import csv
import html
import json
import math
import uuid
from boards import BOARDS

ROOT=Path(__file__).resolve().parent
uid=lambda: str(uuid.uuid4())
q=lambda s:'"'+str(s).replace('\\','\\\\').replace('"','\\"')+'"'


def pads(part):
    kind=part.package
    if kind.startswith("HDR"):
        return [(i,0,(i-1)*2.54,1.8,1.8,True) for i in part.pins]
    if kind in ("R0805","C0805"):
        return [(1,-.95,0,1.15,1.5,False),(2,.95,0,1.15,1.5,False)]
    if kind=="SOD323": return [(1,-1.05,0,.8,.8,False),(2,1.05,0,.8,.8,False)]
    if kind=="TO247": return [(1,-5.45,0,3,3,True),(2,0,0,3,3,True),(3,5.45,0,3,3,True)]
    if kind=="SHUNT4": return [(1,-5,-2.5,3,3,True),(2,5,-2.5,3,3,True),(3,-5,2.5,2,2,True),(4,5,2.5,2,2,True)]
    if kind=="TSSOP28":
        return [(i,-3.1,-4.225+(i-1)*.65,1.6,.4,False) for i in range(1,15)]+[(i,3.1,4.225-(i-15)*.65,1.6,.4,False) for i in range(15,29)]
    if kind=="SOIC8":
        return [(i,-2.8,-1.905+(i-1)*1.27,1.55,.6,False) for i in range(1,5)]+[(i,2.8,1.905-(i-5)*1.27,1.55,.6,False) for i in range(5,9)]
    if kind=="VSSOP8":
        return [(i,-2.1,-.975+(i-1)*.65,.9,.4,False) for i in range(1,5)]+[(i,2.1,.975-(i-5)*.65,.9,.4,False) for i in range(5,9)]
    if kind=="SOT235": return [(1,-1.15,-.95,1,.6,False),(2,-1.15,0,1,.6,False),(3,-1.15,.95,1,.6,False),(4,1.15,.95,1,.6,False),(5,1.15,-.95,1,.6,False)]
    if kind=="SOT23": return [(1,-1.15,-.95,1,.7,False),(2,-1.15,.95,1,.7,False),(3,1.15,0,1,.7,False)]
    raise ValueError(kind)


def point_segment(p,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]
    t=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy))) if dx*dx+dy*dy else 0
    return math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)


def segment_distance(a,b,c,d):
    def cross(p,q,r): return (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
    if cross(a,b,c)*cross(a,b,d)<0 and cross(c,d,a)*cross(c,d,b)<0: return 0
    return min(point_segment(p,x,y) for p,x,y in ((a,c,d),(b,c,d),(c,a,b),(d,a,b)))


def schematic(name,parts,out):
    root=uid(); symbols=[]; instances=[]; wires=[]
    for index,p in enumerate(parts):
        # Separate component symbol and actual numbered pins, all nets explicit.
        count=len(p.pins); left=(count+1)//2; height=max(5,(left-1)*2.54/2+3)
        key=f"GP:{p.ref}_{p.package}"
        symbol=[f'(symbol {q(key)} (pin_names (offset 0.5)) (in_bom yes) (on_board yes)',
          f'(property "Reference" {q(p.ref)} (at 0 {height+3} 0) (effects (font (size 1 1))))',
          f'(property "Value" {q(p.value)} (at 0 {height+1.5} 0) (effects (font (size 1 1))))',
          f'(property "Footprint" {q("GP:"+p.ref+"_"+p.package)} (at 0 0 0) (effects (font (size 1 1)) hide))',
          f'(symbol {q(p.ref+"_"+p.package+"_0_1")} (rectangle (start -8 {height}) (end 8 {-height}) (stroke (width 0.2) (type default)) (fill (type background))))',
          f'(symbol {q(p.ref+"_"+p.package+"_1_1")}']
        locations={}
        for idx,(number,net) in enumerate(p.pins.items()):
            isleft=idx<left; row=idx if isleft else idx-left
            x=-12.7 if isleft else 12.7; y=(left-1)*1.27-row*2.54
            locations[number]=(x,y,isleft)
            label=str(number)
            if p.ref=="U1" and name=="meter_adc":
                label={1:"AIN8",2:"AIN9",3:"AINCOM",4:"CAPP",5:"CAPN",6:"AVDD",7:"AVSS",8:"REFOUT",9:"START",10:"CS",11:"SCLK",12:"DIN",13:"DOUT",14:"DRDY",15:"CLKIN",16:"XTAL2",17:"BYPASS",18:"DGND",19:"DVDD",20:"RESET",21:"AIN0/REFP1",22:"AIN1/REFN1",23:"AIN2",24:"AIN3",25:"AIN4",26:"AIN5",27:"AIN6",28:"AIN7"}[number]
            electrical="passive"
            if name=="isolation_signal":
                if p.package=="SOIC16W":
                    electrical="power_in" if number in (1,2,8,9,15,16) else "output" if number in (6,12,13,14) else "input"
                elif p.ref in ("J1","J2") and number in (1,2): electrical="power_out"
            if name=="meter_adc" and p.ref=="J2" and number in (1,2,3,5,6): electrical="power_out"
            if name=="meter_adc" and p.ref=="U1":
                if number in (6,7,18,19): electrical="power_in"
                elif number in (8,17): electrical="power_out"
                elif number in (4,5,13,14): electrical="output"
                elif number in (9,10,11,12,15,16,20): electrical="input"
            if p.ref=="U2" and name=="meter_adc": electrical={2:"power_in",4:"power_in",6:"power_out"}.get(number,"passive")
            if p.value=="OPA197IDBVR": electrical={1:"output",2:"power_in",3:"input",4:"input",5:"power_in"}[number]
            symbol.append(f'(pin {electrical} line (at {x} {y} {0 if isleft else 180}) (length 5.08) (name {q(label)} (effects (font (size 0.85 0.85)))) (number {q(number)} (effects (font (size 0.85 0.85)))))')
        symbol+=['))']; symbols.append('\n'.join(symbol))
        # Multi-page-sized A2 sheet gives every component and net readable space.
        col=index%6; row=index//6; sx=50.8+col*88.9; sy=50.8+row*43.18
        sid=uid()
        instances += [f'(symbol (lib_id {q(key)}) (at {sx} {sy} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid {q(sid)})',
          f'(property "Reference" {q(p.ref)} (at {sx} {sy-height-3} 0) (effects (font (size 1 1))))',
          f'(property "Value" {q(p.value)} (at {sx} {sy-height-1.5} 0) (effects (font (size 1 1))))',
          f'(property "Footprint" {q("GP:"+p.ref+"_"+p.package)} (at {sx} {sy} 0) (effects (font (size 1 1)) hide))',
          f'(instances (project {q(name)} (path {q("/"+root)} (reference {q(p.ref)}) (unit 1)))))']
        p.schematic_uuid=sid
        for number,net in p.pins.items():
            px,py,l=locations[number]; x,y=sx+px,sy-py
            if net.startswith("NC_"):
                wires.append(f'(no_connect (at {x} {y}) (uuid {q(uid())}))'); continue
            ex=x+(-5.08 if l else 5.08)
            wires += [f'(wire (pts (xy {x} {y}) (xy {ex} {y})) (stroke (width 0) (type default)) (uuid {q(uid())}))',
              f'(label {q(net)} (at {ex} {y} 0) (effects (font (size 0.8 0.8)) (justify {"right" if l else "left"} bottom)) (uuid {q(uid())}))']
    text='\n'.join(['(kicad_sch (version 20250114) (generator "eeschema")',f'(uuid {q(root)})','(paper "A2")',
       f'(title_block (title {q(name+" component development schematic")}) (rev "D-dev") (comment 1 "NOT FOR FABRICATION - entire workstation safety chain incomplete"))',
       '(lib_symbols',*symbols,')',*instances,*wires,')'])
    (out/f"{name}.kicad_sch").write_text(text)
    return root


def layout(name,parts,board,out,schroot):
    nets=sorted({v for p in parts for v in p.pins.values() if not v.startswith("NC_")})
    netid={v:i+1 for i,v in enumerate(nets)}
    w,h=board["width"],board["depth"]
    lines=['(kicad_pcb (version 20241229) (generator "pcbnew")','(general (thickness 1.6))','(paper "A4")',
       '(layers (0 "F.Cu" signal) (31 "B.Cu" signal) (34 "B.Paste" user) (35 "F.Paste" user) (36 "B.SilkS" user "b.silkscreen") (37 "F.SilkS" user "f.silkscreen") (38 "B.Mask" user) (39 "F.Mask" user) (44 "Edge.Cuts" user) (46 "B.CrtYd" user) (47 "F.CrtYd" user) (48 "B.Fab" user) (49 "F.Fab" user))',
       '(setup (pad_to_mask_clearance 0))','(net 0 "")']
    lines += [f'(net {netid[n]} {q(n)})' for n in nets]
    padlist=[]; svg=[]
    for p in parts:
        lines += [f'(footprint {q("GP:"+p.ref+"_"+p.package)} (layer "F.Cu") (at {p.x} {p.y}) (uuid {q(uid())})',
          f'(property "Reference" {q(p.ref)} (at 0 -2.5 0) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))',
          f'(property "Value" {q(p.value)} (at 0 2.5 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))',
          f'(path {q("/"+schroot+"/"+p.schematic_uuid)})',
          f'(attr {"through_hole" if p.package.startswith("HDR") else "smd"})']
        for number,dx,dy,pw,ph,through in pads(p):
            n=p.pins[number]; nid=netid.get(n,0)
            net=f'(net {nid} {q(n)})' if nid else ''
            kind='thru_hole circle' if through else 'smd rect'
            drill='(drill 1)' if through else ''
            layers='"*.Cu" "*.Mask"' if through else '"F.Cu" "F.Paste" "F.Mask"'
            lines.append(f'(pad {q(number)} {kind} (at {dx} {dy}) (size {pw} {ph}) {drill} (layers {layers}) {net} (uuid {q(uid())}))')
            padlist.append(dict(ref=p.ref,pin=number,x=p.x+dx,y=p.y+dy,w=pw,h=ph,net=n if nid else None,through=through))
            svg.append(f'<rect x="{p.x+dx-pw/2}" y="{p.y+dy-ph/2}" width="{pw}" height="{ph}" fill="#d1a447"/>')
        lines.append(')')
        svg.append(f'<text x="{p.x+2}" y="{p.y-2}" font-size="1.7" fill="white">{html.escape(p.ref)}</text>')
    holes=[(5,5),(w-5,5),(w-5,h-5),(5,h-5)]
    for i,(x,y) in enumerate(holes,1):
        lines.append(f'(footprint "GP:M3_NPTH" (layer "F.Cu") (at {x} {y}) (uuid {q(uid())}) (property "Reference" "H{i}" (at 0 -3 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness .15)))) (attr exclude_from_pos_files exclude_from_bom) (pad "" np_thru_hole circle (at 0 0) (size 3.2 3.2) (drill 3.2) (layers "*.Cu" "*.Mask") (uuid {q(uid())})))')
        svg.append(f'<circle cx="{x}" cy="{y}" r="1.6" fill="#ddd"/>')
    segments=[]; routed=0; required=0
    def clear(a,b,net):
        if min(a[0],b[0],a[1],b[1])<2 or max(a[0],b[0])>w-2 or max(a[1],b[1])>h-2: return False
        if any(point_segment(p,a,b)<3.5 for p in holes): return False
        for p in padlist:
            if p["net"]!=net and point_segment((p["x"],p["y"]),a,b)<math.hypot(p["w"],p["h"])/2+.35: return False
        return all(n==net or segment_distance(a,b,c,d)>.55 for c,d,n in segments)
    for net in nets:
        ps=[p for p in padlist if p["net"]==net]
        if len(ps)<2: continue
        joined=[ps[0]]; pending=ps[1:]; required+=len(pending)
        while pending:
            a,b=min(((a,b) for a in joined for b in pending),key=lambda ab:math.hypot(ab[0]["x"]-ab[1]["x"],ab[0]["y"]-ab[1]["y"]))
            aa=(a["x"],a["y"]); bb=(b["x"],b["y"])
            candidates=[[aa,(bb[0],aa[1]),bb],[aa,(aa[0],bb[1]),bb]]
            for route in candidates:
                edges=[(x,y) for x,y in zip(route,route[1:]) if x!=y]
                if all(clear(x,y,net) for x,y in edges):
                    segments.extend((x,y,net) for x,y in edges); routed+=1; break
            joined.append(b); pending.remove(b)
    for a,b,n in segments:
        lines.append(f'(segment (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) (width 0.2) (layer "F.Cu") (net {netid[n]}) (uuid {q(uid())}))')
        svg.append(f'<path d="M{a[0]},{a[1]} L{b[0]},{b[1]}" stroke="#ec6262" stroke-width=".2" fill="none"/>')
    for a,b in [((0,0),(w,0)),((w,0),(w,h)),((w,h),(0,h)),((0,h),(0,0))]:
        lines.append(f'(gr_line (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) (stroke (width .05) (type default)) (layer "Edge.Cuts") (uuid {q(uid())}))')
    lines.append(f'(gr_text "{name} D-dev NOT FOR FABRICATION" (at {w/2} {h-3}) (layer "F.SilkS") (effects (font (size 1 1) (thickness .15))))')
    lines.append(')')
    (out/f"{name}.kicad_pcb").write_text('\n'.join(lines))
    (out/f"{name}_layout_REVIEW.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-4 -8 {w+8} {h+16}" width="{w*7}" height="{h*7}"><rect width="{w}" height="{h}" fill="#164832" stroke="#ddd" stroke-width=".3"/>'+''.join(svg)+f'<text x="2" y="{h+5}" font-size="2.5" fill="#b32f19">Placed PCB / partial local routes / NOT FOR FABRICATION</text></svg>')
    return {"board":name,"placed_components":len(parts),"pads":len(padlist),"local_connections_routed":routed,
       "connection_tree_edges":required,"uncompleted_tree_edges":required-routed,"KiCad_ERC_DRC_run":False,
       "routing_status":"PARTIAL_NOT_RELEASED","fabrication_released":False,"pad_records":padlist}


def main():
    config=json.loads((ROOT/"design.json").read_text()); reports=[]; netlists={}; bom=[]
    for name,factory in BOARDS.items():
        parts=factory(); out=ROOT/"electronics"/name; out.mkdir(parents=True,exist_ok=True)
        root=schematic(name,parts,out)
        reports.append(layout(name,parts,config[name],out,root))
        netlists[name]=[{"ref":p.ref,"value":p.value,"package":p.package,"pins":p.pins,"placement_mm":[p.x,p.y],"mpn":p.mpn} for p in parts]
        bom += [{"board":name,"ref":p.ref,"value":p.value,"package":p.package,"reference_MPN":p.mpn,"status":"UNVERIFIED_SELECTED_FOR_DEVELOPMENT_NOT_PROCUREMENT"} for p in parts]
    (ROOT/"electronics"/"connectivity.json").write_text(json.dumps(netlists,indent=2))
    (ROOT/"electronics"/"layout-checks.json").write_text(json.dumps(reports,indent=2))
    with (ROOT/"electronics"/"reference-parts.csv").open("w",newline="",encoding="utf-8-sig") as f:
        writer=csv.DictWriter(f,fieldnames=list(bom[0])); writer.writeheader(); writer.writerows(bom)
    print(json.dumps([{k:v for k,v in r.items() if k!="pad_records"} for r in reports],indent=2))


if __name__=="__main__": main()
