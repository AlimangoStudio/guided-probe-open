"""Run using KiCad's bundled Python. Register actual project-local libraries."""
from pathlib import Path
import re
import pcbnew
ROOT=Path(__file__).resolve().parent

def balanced(source,start):
    depth=0;quoted=False;escape=False
    for i in range(start,len(source)):
        char=source[i]
        if escape:escape=False;continue
        if char=='\\' and quoted:escape=True;continue
        if char=='"':quoted=not quoted
        if not quoted:
            if char=='(':depth+=1
            elif char==')':
                depth-=1
                if depth==0:return source[start:i+1]
    raise ValueError('Unbalanced source')

def main():
    for folder in (ROOT/'electronics').iterdir():
        if not folder.is_dir():continue
        name=folder.name;sch=(folder/(name+'.kicad_sch')).read_text()
        lib=balanced(sch,sch.index('(lib_symbols'))
        lib=re.sub(r'\(symbol "GP:', '(symbol "',lib)
        lib=lib.replace('(lib_symbols','(kicad_symbol_lib (version 20241209) (generator "kicad_symbol_editor")',1)
        (folder/'GP.kicad_sym').write_text(lib)
        (folder/'sym-lib-table').write_text('(sym_lib_table (version 7) (lib (name "GP") (type "KiCad") (uri "${KIPRJMOD}/GP.kicad_sym") (options "") (descr "Project development symbols; not qualified hardware")))')
        board=pcbnew.LoadBoard(str(folder/(name+'.kicad_pcb')))
        footprint_dir=folder/'GP.pretty';footprint_dir.mkdir(exist_ok=True)
        for fp in board.GetFootprints():
            # Save the exact board geometry, rather than pretending it matches a stock library.
            pcbnew.PCB_IO_MGR.FindPlugin(pcbnew.PCB_IO_MGR.KICAD_SEXP).FootprintSave(str(footprint_dir),fp)
        (folder/'fp-lib-table').write_text('(fp_lib_table (version 7) (lib (name "GP") (type "KiCad") (uri "${KIPRJMOD}/GP.pretty") (options "") (descr "Project development footprints; dimensional qualification pending")))')
        pcbnew.SaveBoard(str(folder/(name+'.kicad_pcb')),board)

if __name__=='__main__':main()
