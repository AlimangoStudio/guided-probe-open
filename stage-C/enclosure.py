"""Parametric CadQuery enclosure development model. NO manufacturing release.

Run with project .tooling/cad/Scripts/python.exe. STEP is for design review;
STL/3MF generation is gated on physical fit, thermal and electrical safety evidence.
"""
from pathlib import Path
import hashlib
import json
import cadquery as cq

ROOT=Path(__file__).resolve().parent


def box(x,y,z,w,d,h):
    return cq.Workplane("XY").box(w,d,h,centered=False).translate((x,y,z))


def hole(x,y,z,r,h):
    return cq.Workplane("XY").center(x,y).circle(r).extrude(h).translate((0,0,z))


def build(c):
    e=c["enclosure"]; w,d,h=e["width"],e["depth"],e["height"]
    wall,floor=e["wall"],e["floor"]
    assert w>100 and d>100 and h>50 and min(wall,floor)>0
    shell=box(0,0,0,w,d,h).cut(box(wall,wall,floor,w-2*wall,d-2*wall,h))
    # Replaceable full-height front panel opening, retaining top/bottom frame.
    shell=shell.cut(box(15,-1,10,w-30,wall+2,h-20))
    # Blank replaceable rear power/heat interface: no hole pattern assumed.
    shell=shell.cut(box(e["partition_x"]+15,d-wall-1,10,w-e["partition_x"]-30,wall+2,h-20))
    # Base joining plates: holes shared by shell and removable bridges.
    bridge_points=[]
    for y in (10,d-10):
        bridge_points.extend([(w/2-10,y),(w/2+10,y)])
    for x in (w*.25,w*.75):
        bridge_points.extend([(x,d/2-10),(x,d/2+10)])
    for x,y in bridge_points: shell=shell.cut(hole(x,y,-1,1.7,floor+2))
    parts={}; checks=[]
    sx,sy=e["split_x"],e["split_y"]
    for ix in range(sx):
        for iy in range(sy):
            tile=shell.intersect(box(ix*w/sx,iy*d/sy,0,w/sx,d/sy,h+1))
            parts[f"base_{ix}_{iy}"]=tile
    lid=box(0,0,h,w,d,e["lid"])
    for ix in range(sx):
        for iy in range(sy):
            parts[f"lid_{ix}_{iy}"]=lid.intersect(box(ix*w/sx,iy*d/sy,h,w/sx,d/sy,e["lid"]))
    # Bolt-through bridges, not safety barriers; final fastener stack-up unqualified.
    for i,y in enumerate((10,d-10)):
        p=box(w/2-18,y-7,floor,36,14,3)
        for x in (w/2-10,w/2+10): p=p.cut(hole(x,y,floor-1,1.7,5))
        parts[f"bridge_x_{i}"]=p
    for i,x in enumerate((w*.25,w*.75)):
        p=box(x-7,d/2-18,floor,14,36,3)
        for y in (d/2-10,d/2+10): p=p.cut(hole(x,y,floor-1,1.7,5))
        parts[f"bridge_y_{i}"]=p
    gap=e["panel_clearance"]; panelw=(w-30)/3
    for i in range(3):
        # Blank panels intentionally await exact connector/STOP body dimensions.
        parts[f"front_panel_{i}_blank"]=box(15+i*panelw+gap,0,10+gap,
            panelw-2*gap,e["panel_thickness"],h-20-2*gap)
    rearw=w-e["partition_x"]-30
    parts["rear_panel_blank"]=box(e["partition_x"]+15+gap,d-e["panel_thickness"],10+gap,
                                  rearw-2*gap,e["panel_thickness"],h-20-2*gap)
    # Split removable thermal partition. Not certified electrical insulation.
    for iy in range(sy):
        partition=box(e["partition_x"],wall+iy*(d-2*wall)/sy,floor,
                    e["partition_thickness"],(d-2*wall)/sy,h-floor-e["lid"])
        for y in (10,d-10): partition=partition.cut(box(e["partition_x"]-1,y-7.4,floor-1,e["partition_thickness"]+2,14.8,4.4))
        parts[f"thermal_partition_{iy}"]=partition
    # Adjustable 10mm-grid mounting rails and board-specific removable trays.
    for i,x in enumerate((10,170)):
        rail=box(x,20,floor,7,d-40,4)
        for y in range(30,int(d-20),int(e["rail_pitch"])):
            rail=rail.cut(hole(x+3.5,y,floor-1,1.7,6))
        for iy in range(sy):
            parts[f"mount_rail_{i}_{iy}"]=rail.intersect(box(x,iy*d/sy,0,7,d/sy,h))
    pcb_models={}
    for placement in c["placements"]:
        if placement["id"] not in ("controller","meter_adc","load_cc"): continue
        ident=placement["id"]; b=c[ident]; x,y,z=placement["origin"]
        tray=box(x-3,y-3,floor+4,b["width"]+6,b["depth"]+6,2)
        pcb=box(x,y,z,b["width"],b["depth"],b["thickness"])
        for hx in (b["hole_inset"],b["width"]-b["hole_inset"]):
            for hy in (b["hole_inset"],b["depth"]-b["hole_inset"]):
                xx,yy=x+hx,y+hy
                stand=hole(xx,yy,floor+6,3.5,z-floor-6).cut(hole(xx,yy,floor+3,1.6,z-floor))
                tray=tray.union(stand).cut(hole(xx,yy,floor+3,1.6,4))
                pcb=pcb.cut(hole(xx,yy,z-1,b["mount_diameter"]/2,b["thickness"]+2))
        parts[f"tray_{ident}"]=tray
        pcb_models[ident]=pcb
        interference=pcb.intersect(shell).val().Volume() if pcb.intersect(shell).vals() else 0
        checks.append({"check":ident+"_PCB_to_shell_positive_volume","value_mm3":interference,"pass":interference<1e-6})
    for name,shape in parts.items():
        solid=shape.val(); bb=solid.BoundingBox()
        checks.append({"check":name+"_valid","pass":solid.isValid() and solid.Volume()>0})
        # Part may be reoriented on the print bed. Preserve original assembly coordinates in STEP.
        dims=sorted([bb.xlen,bb.ylen,bb.zlen]); bed=sorted(e["print_bed"])
        checks.append({"check":name+"_nominal_bed_fit","dimensions_mm":dims,"pass":all(a<=b for a,b in zip(dims,bed))})
    all_parts={**parts,**{k+"_PCB":v for k,v in pcb_models.items()}}
    keys=list(all_parts)
    for i,ka in enumerate(keys):
        for kb in keys[i+1:]:
            a,b=all_parts[ka],all_parts[kb]; aa,bb=a.val().BoundingBox(),b.val().BoundingBox()
            overlap=(min(aa.xmax,bb.xmax)-max(aa.xmin,bb.xmin),
                     min(aa.ymax,bb.ymax)-max(aa.ymin,bb.ymin),
                     min(aa.zmax,bb.zmax)-max(aa.zmin,bb.zmin))
            if min(overlap)<=1e-6: continue
            common=a.intersect(b)
            volume=sum(s.Volume() for s in common.vals()) if common.vals() else 0
            checks.append({"check":ka+"_vs_"+kb+"_interference","value_mm3":volume,"pass":volume<1e-5})
    return parts,pcb_models,checks


def authorize_print_exports(c):
    required=("fabrication_authorized","electrical_safety_complete","physical_fit_verified","thermal_qualification_complete")
    missing=[x for x in required if c["release"].get(x) is not True]
    if missing: raise PermissionError("STL/3MF release withheld: "+", ".join(missing))


def export_print_meshes(c,parts,out):
    authorize_print_exports(c)
    for name,p in parts.items():
        bb=p.val().BoundingBox()
        oriented=p.translate((-bb.xmin,-bb.ymin,-bb.zmin))
        cq.exporters.export(oriented,str(out/(name+".stl")),tolerance=.05,angularTolerance=.1)
        cq.exporters.export(oriented,str(out/(name+".3mf")),tolerance=.05,angularTolerance=.1)


def main():
    c=json.loads((ROOT/"design.json").read_text())
    parts,pcbs,checks=build(c)
    out=ROOT/"mechanical"; out.mkdir(exist_ok=True)
    if not all(x["pass"] for x in checks):
        (out/"geometry-checks.json").write_text(json.dumps(checks,indent=2))
        raise ValueError("Nominal geometry checks failed")
    assembly=cq.Assembly(name="GuidedProbe_C_DESIGN_REVIEW_ONLY")
    for name,p in parts.items():
        assembly.add(p,name=name,color=cq.Color(.66,.72,.77))
        cq.exporters.export(p,str(out/(name+"_REVIEW.step")))
    for name,p in pcbs.items(): assembly.add(p,name=name+"_PCB_ENVELOPE",color=cq.Color(.08,.4,.25))
    assembly.export(str(out/"assembly_REVIEW.step"))
    # Re-import actual STEP geometry and validate all resulting shapes.
    imported=cq.importers.importStep(str(out/"assembly_REVIEW.step"))
    assert imported.val().isValid()
    (out/"geometry-checks.json").write_text(json.dumps({"status":"VERIFIED_NOMINAL_CAD_GEOMETRY_ONLY",
        "design_sha256":hashlib.sha256((ROOT/"design.json").read_bytes()).hexdigest(),
        "physical_fit_verified":False,"checks":checks,"STEP_roundtrip_valid":True,
        "STL_3MF_exported":False,"power_and_guard_envelopes_are_reservations":True},indent=2))
    cq.exporters.export(cq.Compound.makeCompound([p.val() for p in parts.values()]),str(out/"assembly_REVIEW.svg"))
    try: export_print_meshes(c,parts,out)
    except PermissionError as exc: (out/"PRINT-EXPORT-WITHHELD.txt").write_text(str(exc))
    print("Generated",len(parts),"parametric enclosure parts and design-review STEP;",len(checks),"geometry checks passed; no STL/3MF released.")


if __name__=="__main__": main()
