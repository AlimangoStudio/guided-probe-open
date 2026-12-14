"""Unpowered two/four-knob ergonomic mockups; actual component fit unverified."""
from pathlib import Path
import sys,json,hashlib
import cadquery as cq
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-C'))
import enclosure


def dummy_knob():
    knob=cq.Workplane('XY').circle(10).extrude(10).faces('<Z').workplane().circle(3.3).extrude(5)
    # Broad flat face on the bed, with the inert locating peg pointing upward.
    knob=knob.rotate((0,0,0),(1,0,0),180)
    return knob.translate((0,0,-knob.val().BoundingBox().zmin))

def main():
    config=json.loads((ROOT.parent/'stage-C/design.json').read_text())
    parts,_,_=enclosure.build(config);base=parts['front_panel_0_blank'];bb=base.val().BoundingBox()
    out=ROOT/'mechanical';out.mkdir(exist_ok=True)
    variants={'two':[(45,40,'SELECT'),(95,40,'ADJUST')],
              'four':[(45,60,'INSTR'),(95,60,'FUNC'),(45,30,'RANGE'),(95,30,'WORKFLOW')]}
    records=[]
    for name,centers in variants.items():
        panel=base.cut(enclosure.box(55,-1,81,30,5,18))
        for x,z,label in centers:
            panel=panel.cut(cq.Workplane('XZ').center(x,z).circle(7.3/2).extrude(5,both=True))
        assert panel.val().isValid() and len(panel.solids().vals())==1
        cq.exporters.export(panel,str(out/(name+'_panel_REVIEW.step')))
        # These meshes authorize only an inert ergonomic mockup with dummy controls.
        flat=panel.rotate((0,0,0),(1,0,0),90);fbb=flat.val().BoundingBox();flat=flat.translate((-fbb.xmin,-fbb.ymin,-fbb.zmin))
        for ext in ('stl','3mf'):cq.exporters.export(flat,str(out/(name+'_panel_UNPOWERED_MOCKUP.'+ext)))
        svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="700" height="720" viewBox="0 0 120 124"><rect x="4" y="4" width="{bb.xlen}" height="{bb.zlen}" rx="1" fill="#dce5e9" stroke="#243a48" stroke-width=".4"/>']
        def xy(x,z):return x-bb.xmin+4,bb.zmax-z+4
        x,y=xy(55,99);svg.append(f'<rect x="{x}" y="{y}" width="30" height="18" fill="#142330"/><text x="{x+15}" y="{y+10}" text-anchor="middle" font-size="3" fill="white">STATUS OLED</text>')
        for x,z,label in centers:
            xx,yy=xy(x,z);svg.append(f'<circle cx="{xx}" cy="{yy}" r="10" fill="#648594" stroke="#243a48" stroke-width=".3"/><circle cx="{xx}" cy="{yy}" r="3.65" fill="white"/><text x="{xx}" y="{yy+15}" font-size="3" text-anchor="middle">{label}</text>')
        svg.append(f'<text x="60" y="117" font-size="3" fill="#a3322b" text-anchor="middle">{name.upper()} KNOBS · UNPOWERED MOCKUP ONLY</text></svg>')
        (out/(name+'_panel_PREVIEW.svg')).write_text(''.join(svg),encoding='utf-8')
        records.append({'profile':name,'centers_xz_mm':centers,'CAD_valid':True,'actual_part_fit_verified':False,'electrical_release':False})
    knob=dummy_knob()
    cq.exporters.export(knob,str(out/'dummy_knob_UNPOWERED_MOCKUP.stl'))
    (out/'RELEASE.json').write_text(json.dumps({'purpose':'INERT_ERGONOMIC_MOCKUP_ONLY','basis':'Prior authorized unpowered prototype plus requested HMI comparison',
        'final_knob_count':None,'recommendation':'FOUR_PROVISIONAL','energized_operation':False,'real_encoder_or_OLED_fit_verified':False,
        'shaft_holes_are_provisional_mm':7.3,'profiles':records},indent=2))
    (out/'PRINT-READ-ME.txt').write_text('UNPOWERED ERGONOMIC MOCKUP ONLY. Use inert dummy knobs and a printed status-screen card. Do not install wiring, powered electronics, hot parts or an energized DUT. Shaft/window dimensions are provisional; this is not a purchased-component fit approval or a fire-rated enclosure. The two- and four-knob layouts remain alternatives pending usability review.\n')
    print('Generated two/four-knob CAD, STEP, previews and separate inert mockup meshes; no energized release.')

if __name__=='__main__':main()
