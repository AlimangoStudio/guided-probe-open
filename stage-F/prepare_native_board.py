"""Register local libraries and synchronize a newly generated development board."""
from pathlib import Path
import argparse,sys,re,subprocess,xml.etree.ElementTree as ET
import pcbnew
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'stage-D'))
from native_libraries import balanced


def synchronize_copper_nets(board,rename):
    # Native export prefixes sheet-local names with '/'. Pads, tracks and
    # zones must all move together; changing pads alone strands old planes.
    for item in list(board.GetTracks())+list(board.Zones()):
        old=item.GetNetname();new=rename.get(old,old)
        if new==old:continue
        info=board.FindNet(new)
        if not info:info=pcbnew.NETINFO_ITEM(board,new);board.Add(info)
        item.SetNet(info)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('board',choices=('fault_latch','load_cc','load_monitor'));name=parser.parse_args().board
    folder=ROOT/'electronics'/name;sch=folder/(name+'.kicad_sch');pcb=folder/(name+'.kicad_pcb')
    text=sch.read_text()
    if name=='load_cc':
        start=text.index('(symbol "GP:J2_HDR6"');old=balanced(text,start);lines=old.splitlines()
        for i,line in enumerate(lines):
            if '(pin passive line' in line and any(f'(number "{n}"' in line for n in (1,2,3,6)):
                lines[i]=line.replace('(pin passive line','(pin power_out line')
        text=text[:start]+'\n'.join(lines)+text[start+len(old):];sch.write_text(text)
    lib=balanced(text,text.index('(lib_symbols'))
    lib=re.sub(r'\(symbol "GP:', '(symbol "',lib).replace('(lib_symbols','(kicad_symbol_lib (version 20241209) (generator "kicad_symbol_editor")',1)
    (folder/'GP.kicad_sym').write_text(lib)
    (folder/'sym-lib-table').write_text('(sym_lib_table (version 7) (lib (name "GP") (type "KiCad") (uri "${KIPRJMOD}/GP.kicad_sym") (options "") (descr "Development symbols; hardware unqualified")))')
    board=pcbnew.LoadBoard(str(pcb));fpdir=folder/'GP.pretty';fpdir.mkdir(exist_ok=True)
    for fp in board.GetFootprints():pcbnew.PCB_IO_MGR.FindPlugin(pcbnew.PCB_IO_MGR.KICAD_SEXP).FootprintSave(str(fpdir),fp)
    (folder/'fp-lib-table').write_text('(fp_lib_table (version 7) (lib (name "GP") (type "KiCad") (uri "${KIPRJMOD}/GP.pretty") (options "") (descr "Development footprints; dimensional review pending")))')
    net=folder/'native.net.xml';cli=ROOT.parent/'.tooling/kicad/bin/kicad-cli.exe'
    subprocess.run([str(cli),'sch','export','netlist',str(sch),'--format','kicadxml','--output',str(net)],check=True,capture_output=True)
    expected={};rename={}
    for item in ET.parse(net).getroot().findall('./nets/net'):
        label=item.attrib['name']
        if label.startswith('/'):rename[label[1:]]=label
        for node in item.findall('node'):expected[(node.attrib['ref'],node.attrib['pin'])]=label
    source=pcb.read_text();source=re.sub(r'\(net \d+ "([^"\n]*)"\)',lambda m:m.group(0).replace('"'+m[1]+'"','"'+rename.get(m[1],m[1])+'"'),source);pcb.write_text(source)
    board=pcbnew.LoadBoard(str(pcb))
    for fp in board.GetFootprints():
        if fp.GetReference().startswith('H'):fp.SetAttributes(fp.GetAttributes()|pcbnew.FP_BOARD_ONLY);continue
        for pad in fp.Pads():
            label=expected.get((fp.GetReference(),pad.GetNumber()))
            if label is None:continue
            info=board.FindNet(label)
            if not info:info=pcbnew.NETINFO_ITEM(board,label);board.Add(info)
            pad.SetNet(info)
    synchronize_copper_nets(board,rename)
    pcbnew.SaveBoard(str(pcb),board);print(name,'local libraries/netlist synchronized; native checks required.')


if __name__=='__main__':main()
