"""Editable replacement panel, nominal cutout study only; no print release."""
from pathlib import Path
import sys,json
import cadquery as cq
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-C'))
import enclosure

def main():
    config=json.loads((ROOT.parent/'stage-C/design.json').read_text())
    params=json.loads((ROOT/'hmi_panel_parameters.json').read_text())
    assert params['STL_3MF_release'] is False and params['energized_release'] is False
    parts,_,_=enclosure.build(config)
    panel=parts['front_panel_'+str(params['reference_front_panel'])+'_blank']
    thickness=config['enclosure']['panel_thickness']
    x,z=params['window_center_x'],params['window_center_z']
    panel=panel.cut(enclosure.box(x-params['window_width']/2,-1,z-params['window_height']/2,params['window_width'],thickness+2,params['window_height']))
    for x,z in params['encoder_centers']:
        cutter=cq.Workplane('XZ').center(x,z).circle(params['shaft_clearance_diameter']/2).extrude(thickness+2,both=True)
        panel=panel.cut(cutter)
    assert panel.val().isValid() and len(panel.solids().vals())==1
    out=ROOT/'mechanical';out.mkdir(exist_ok=True)
    cq.exporters.export(panel,str(out/'hmi_panel_REVIEW.step'))
    cq.exporters.export(panel,str(out/'hmi_panel_REVIEW.svg'),opt={'projectionDir':(0,-1,0),'showAxes':False})
    (out/'geometry-checks.json').write_text(json.dumps({'status':'VERIFIED_NOMINAL_SOLID_ONLY','valid':True,
       'volume_mm3':panel.val().Volume(),'actual_component_fit':'UNVERIFIED','STL_3MF_released':False,'energized_release':False},indent=2))
    print('Generated valid replacement-panel review STEP/SVG; physical cutouts/mounts unqualified, no STL/3MF.')

if __name__=='__main__':main()
