"""Match board net names to native schematic exports, including explicit NCs."""
from pathlib import Path
import xml.etree.ElementTree as ET,re,pcbnew
ROOT=Path(__file__).resolve().parent

def main():
    for name in ('controller','meter_adc','load_cc','isolation_signal'):
        folder=ROOT/'electronics'/name;path=folder/(name+'.kicad_pcb')
        root=ET.parse(folder/(name+'_native.net.xml')).getroot();expected={};rename={}
        for net in root.findall('./nets/net'):
            label=net.attrib['name']
            if label.startswith('/'):rename[label[1:]]=label
            for node in net.findall('node'):expected[(node.attrib['ref'],node.attrib['pin'])]=label
        text=path.read_text()
        text=re.sub(r'\(net "([^"\n]*)"\)',lambda m:'(net "'+rename.get(m[1],m[1])+'")',text)
        path.write_text(text);b=pcbnew.LoadBoard(str(path))
        for fp in b.GetFootprints():
            if fp.GetReference().startswith('H'):
                fp.SetAttributes(fp.GetAttributes()|pcbnew.FP_BOARD_ONLY)
                continue
            for pad in fp.Pads():
                label=expected.get((fp.GetReference(),pad.GetNumber()))
                if label is None:continue
                net=b.FindNet(label)
                if not net:
                    net=pcbnew.NETINFO_ITEM(b,label);b.Add(net)
                pad.SetNet(net)
        if len(list(b.Zones())):pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        pcbnew.SaveBoard(str(path),b)
    print('Matched native hierarchical net names and explicit NCs; mounting holes designated board-only.')

if __name__=='__main__':main()
