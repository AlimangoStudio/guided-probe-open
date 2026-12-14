"""Separate unpowered, non-electrical dimensional-fit print release."""
from pathlib import Path
import sys, json, hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'stage-C'))
import enclosure
import cadquery as cq

ROOT=Path(__file__).resolve().parent

def fit_authorization():
    return {'purpose':'UNPOWERED_DIMENSIONAL_FIT_ONLY','owner_authorized':True,
            'energized_operation_authorized':False,'electrical_fabrication_authorized':False,
            'install_power_components':False,'material_flame_rating_claimed':False,
            'basis':'Owner Stage D instruction 8; independent of energized release gates'}

def main():
    config_path=ROOT.parent/'stage-C/design.json'
    c=json.loads(config_path.read_text())
    assert not any(c['release'].values()),'Do not alter the electrical release to print a fit mockup'
    parts,pcbs,checks=enclosure.build(c)
    assert all(row['pass'] for row in checks)
    out=ROOT/'unpowered-fit';out.mkdir(exist_ok=True)
    manifest=fit_authorization()
    manifest['source_design_sha256']=hashlib.sha256(config_path.read_bytes()).hexdigest()
    manifest['parts']=[]
    for name,solid in parts.items():
        bb=solid.val().BoundingBox()
        # Put thin panel/partition parts flat; keep assembly STEP coordinates unchanged.
        dims=(bb.xlen,bb.ylen,bb.zlen)
        if min(dims)==dims[0]: solid=solid.rotate((0,0,0),(0,1,0),90)
        elif min(dims)==dims[1]: solid=solid.rotate((0,0,0),(1,0,0),90)
        bb=solid.val().BoundingBox()
        solid=solid.translate((-bb.xmin,-bb.ymin,-bb.zmin))
        bb=solid.val().BoundingBox()
        assert bb.xlen<=220.01 and bb.ylen<=220.01 and bb.zlen<=220.01
        filenames=[]
        for extension in ('stl','3mf'):
            p=out/(name+'_UNPOWERED_FIT.'+extension)
            cq.exporters.export(solid,str(p),tolerance=.05,angularTolerance=.1)
            filenames.append({'file':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
        manifest['parts'].append({'name':name,'bed_envelope_mm':[bb.xlen,bb.ylen,bb.zlen],'files':filenames})
    # A separate printed warning tag accompanies this deliberately non-electrical mockup.
    tag=cq.Workplane('XY').box(90,22,2,centered=(False,False,False))
    tag=tag.faces('>Z').workplane(centerOption='CenterOfMass').text('UNPOWERED FIT ONLY',4,.5,combine=True)
    for ext in ('stl','3mf'):cq.exporters.export(tag,str(out/('WARNING_TAG.'+ext)))
    cq.exporters.export(cq.Compound.makeCompound([p.val() for p in parts.values()]),str(out/'assembly_UNPOWERED_FIT.svg'))
    (out/'RELEASE.json').write_text(json.dumps(manifest,indent=2))
    (out/'PRINT-READ-ME.txt').write_text(
        'AUTHORIZED ONLY: unpowered dimensional-fit mockup. No wiring, energized electronics, mains, charged capacitors, power MOSFETs or hot components.\n'
        'Use dummy boards or inert dimensional surrogates. Attach the UNPOWERED FIT ONLY warning tag.\n'
        'These meshes do not authorize an electrical instrument enclosure or establish a flame rating.\n'
        'Fit-check board holes, trays, joining bridges, rails and replaceable panels. Record collisions, shrinkage and fastening issues before revising the common parameters.\n'
        'Slicer settings/supports and material-specific shrinkage need printer review. 3MF files contain meshes, not qualified printer/process settings.\n')
    print('VERIFIED: exported',len(parts),'unpowered fit parts plus warning tag; electrical gates unchanged.')

if __name__=='__main__':main()
