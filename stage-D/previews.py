from pathlib import Path
import subprocess,fitz,json,urllib.request,re
ROOT=Path(__file__).resolve().parent
CLI=ROOT.parent/'.tooling/kicad/bin/kicad-cli.exe'

def main():
    out=ROOT/'previews';out.mkdir(exist_ok=True)
    for name in ('controller','meter_adc','load_cc','isolation_signal'):
        base=ROOT/'electronics'/name
        subprocess.run([str(CLI),'sch','export','pdf',str(base/(name+'.kicad_sch')),'--output',str(out/(name+'_schematic_REVIEW.pdf'))],check=True,capture_output=True)
        svg=base/(name+'_layout_REVIEW.svg')
        subprocess.run([str(CLI),'pcb','export','svg',str(base/(name+'.kicad_pcb')),'--output',str(svg),'--layers','F.Cu,B.Cu,F.Silkscreen,Edge.Cuts','--mode-single','--fit-page-to-board','--exclude-drawing-sheet'],check=True,capture_output=True)
        doc=fitz.open(svg);doc[0].get_pixmap(matrix=fitz.Matrix(2,2)).save(out/(name+'_layout_REVIEW.png'))
        doc=fitz.open(out/(name+'_schematic_REVIEW.pdf'));doc[0].get_pixmap(matrix=fitz.Matrix(.8,.8)).save(out/(name+'_schematic_REVIEW.png'))
    doc=fitz.open(ROOT/'unpowered-fit/assembly_UNPOWERED_FIT.svg');doc[0].get_pixmap(matrix=fitz.Matrix(2,2)).save(out/'unpowered-fit-assembly.png')
    print('Native schematic PDFs and PCB/mechanical review previews generated; no electrical manufacturing exports.')

def start_demo():
    base='http://127.0.0.1:8765'
    with urllib.request.urlopen(base) as r:page=r.read().decode()
    token=page.split('name="session-token" content="')[1].split('"')[0]
    request=urllib.request.Request(base+'/start',data=b'',headers={'X-Session-Token':token,'Origin':base})
    with urllib.request.urlopen(request) as r:print(r.read().decode())

if __name__=='__main__':
    import sys
    if '--start-demo' in sys.argv:start_demo()
    else:main()
