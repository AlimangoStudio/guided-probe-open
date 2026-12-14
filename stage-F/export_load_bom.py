"""Export a reference BOM that must agree with the current native component values."""
from pathlib import Path
import csv,xml.etree.ElementTree as ET
from fault_latch_source import load_revision
from load_monitor_source import parts
ROOT=Path(__file__).resolve().parent


def main():
    rows=[]
    for name,factory in (('load_cc',load_revision),('load_monitor',parts)):
        root=ET.parse(ROOT/'electronics'/name/'native.net.xml').getroot()
        native={p.attrib['ref']:p.findtext('value') for p in root.findall('./components/comp')}
        for part in factory():
            if native.get(part.ref)!=part.value:raise ValueError('Stale native BOM: '+name+'/'+part.ref)
            rows.append(dict(board=name,ref=part.ref,quantity=1,value=part.value,
                development_package=part.package,reference_part_or_note=part.mpn,
                qualification='UNQUALIFIED_DEVELOPMENT_REFERENCE',procurement_authorized=False))
    with (ROOT/'LOAD-DEVELOPMENT-BOM.csv').open('w',newline='',encoding='utf-8') as file:
        writer=csv.DictWriter(file,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print('Native-value-matched development BOM rows:',len(rows))


if __name__=='__main__':main()
