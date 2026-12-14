"""Export current native layout previews for development review only."""
from pathlib import Path
import subprocess
import fitz

ROOT=Path(__file__).resolve().parent


def main():
    out=ROOT/'previews'
    out.mkdir(exist_ok=True)
    cli=ROOT.parent/'.tooling/kicad/bin/kicad-cli.exe'
    for name in ('hmi_interface','meter_adc_four_layer','isolation_signal','fault_latch','load_cc','load_monitor'):
        source=ROOT/'electronics'/name/(name+'.kicad_pcb')
        svg=out/(name+'_DEVELOPMENT_REVIEW.svg')
        subprocess.run([str(cli),'pcb','export','svg',str(source),'--output',str(svg),
            '--layers','F.Cu,F.Silkscreen,Edge.Cuts','--mode-single',
            '--fit-page-to-board','--exclude-drawing-sheet'],check=True,capture_output=True)
        # Native SVG export appends spaces after elements. Remove only line-end
        # whitespace for review diffs; leave board/source bytes untouched.
        svg.write_text('\n'.join(line.rstrip() for line in svg.read_text().splitlines())+'\n')
        with fitz.open(svg) as doc:
            doc[0].get_pixmap(matrix=fitz.Matrix(3,3)).save(out/(name+'_DEVELOPMENT_REVIEW.png'))
        print(svg.name)


if __name__=='__main__':
    main()
