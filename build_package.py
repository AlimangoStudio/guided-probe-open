"""Render the engineering draft and architectural schematic; no fabrication data."""
from pathlib import Path
import csv
import hashlib
import html
import json
import os
import uuid
import zipfile
import markdown
import fitz

ROOT=Path(__file__).resolve().parent


def diagram():
    blocks=[(520,70,"COMPUTER","Original photos + verified coordinates","AI / test planner / measurement records"),
            (80,260,"ISOLATED USB","Data isolation AND isolated power","No bypass USB during measurement"),
            (520,260,"ONE ESP32","Commands / acquisition / hard limits","No local display or selector"),
            (960,260,"HARDWARE SAFETY","NC STOP / watchdog / OVP OCP OTP","Independent latch + relay feedback"),
            (80,490,"FLOATING METER DOMAIN","Protected supervisor + switched AFE","Precision ADC / ESR / Kelvin / clamp"),
            (520,490,"SOURCE DOMAIN","Isolated external adapter + CV/CC","Independent V/I + reverse cutoff"),
            (960,490,"LOAD DOMAIN","CC loop + linear MOSFET bank","100 W target / SOA + thermal cutoff"),
            (80,740,"METER / KELVIN TERMINALS","30 V normal operating limit","450 V / 470 uF fault case UNPROVEN"),
            (520,740,"SOURCE TERMINALS","0-30 V / 0-5 A / 150 W targets","Two-pole normally-open isolation"),
            (960,740,"LOAD TERMINALS","External low-voltage source testing","Not a destructive short killer")]
    p=['<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="980" viewBox="0 0 1400 980">',
       '<defs><marker id="arrow" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto"><path d="M0,0 L0,6 L9,3 z" fill="#365b70"/></marker></defs>',
       '<rect width="1400" height="980" fill="#f4f7fa"/>',
       '<text x="40" y="35" font-family="Arial" font-size="23" fill="#142b3b">Guided Probe Diagnostics - architectural proposal</text>']
    paths=["M690 180 V225 H250 V260", "M420 315 H520", "M960 315 H860",
           "M620 370 V420 H250 V490", "M690 370 V490", "M760 370 V420 H1130 V490",
           "M250 600 V740", "M690 600 V740", "M1130 600 V740"]
    for path in paths:
        p.append(f'<path d="{path}" fill="none" stroke="#365b70" stroke-width="3" marker-end="url(#arrow)"/>')
    p += ['<text x="285" y="237" font-family="Arial" font-size="16" fill="#365b70">isolated wired path</text>',
          '<text x="495" y="453" font-family="Arial" font-size="16" fill="#365b70">isolated data + power interfaces; exact circuits pending</text>']
    for x,y,title,a,b in blocks:
        warning= "TERMINALS" in title
        p.append(f'<rect x="{x}" y="{y}" width="340" height="110" rx="9" fill="white" stroke="{"#ad5a20" if warning else "#357085"}" stroke-width="2"/>')
        for dy,text,size,color in [(29,title,18,"#142b3b"),(58,a,15,"#334d5b"),(83,b,15,"#334d5b")]:
            p.append(f'<text x="{x+15}" y="{y+dy}" font-family="Arial" font-size="{size}" fill="{color}">{html.escape(text)}</text>')
    p += ['<text x="45" y="910" font-family="Arial" font-size="19" fill="#a03e14">UNVERIFIED architecture. NOT a component schematic. NOT FOR FABRICATION.</text>',
          '<text x="45" y="941" font-family="Arial" font-size="16" fill="#334d5b">No source-to-meter internal connection. Hardware interlocks exclude incompatible modes. Safety must be qualified.</text></svg>']
    (ROOT/"block-diagram.svg").write_text("\n".join(p),encoding="utf-8")
    doc=fitz.open(stream="\n".join(p).encode(),filetype="svg")
    pdf=fitz.open("pdf",doc.convert_to_pdf())
    pdf[0].get_pixmap(matrix=fitz.Matrix(.8,.8)).save(ROOT/"block-diagram.png")
    pdf.close(); doc.close()


def kicad_architecture():
    """Embedded generic blocks: architectural signal names, NOT electrical pins."""
    uid=lambda: str(uuid.uuid4())
    rootid=uid()
    esc=lambda s: s.replace('\\','\\\\').replace('"','\\"')
    lines=['(kicad_sch (version 20250114) (generator "eeschema")',f'(uuid "{rootid}")',
           '(paper "A3")',
           '(title_block (title "Architecture only - NOT FOR FABRICATION") (date "2026-12-07") (rev "A") (comment 1 "Generic blocks are not component circuits or PCB footprints"))',
           '(lib_symbols (symbol "GuidedProbe:Block" (pin_names (offset 0.5) hide) (in_bom no) (on_board no)',
           '(property "Reference" "U" (at 0 17 0) (effects (font (size 1.27 1.27))))',
           '(property "Value" "Block" (at 0 14.5 0) (effects (font (size 1.27 1.27))))',
           '(symbol "Block_0_1" (rectangle (start -18 12.7) (end 18 -12.7) (stroke (width 0.254) (type default)) (fill (type background))))',
           '(symbol "Block_1_1"']
    for n in range(1,11):
        left=n<=5; yy=10.16-((n-1)%5)*5.08
        xx=-23.08 if left else 23.08; angle=0 if left else 180
        lines += [f'(pin passive line (at {xx} {yy} {angle}) (length 5.08) (name "P{n}" (effects (font (size 1 1)))) (number "{n}" (effects (font (size 1 1)))))']
    lines += [')))']
    blocks=[("U1","HOST_USB",65,55,["HOST_VBUS","HOST_GND","HOST_DATA",None,None,"USB_BARRIER",None,None,None,None]),
            ("U2","USB_ISOLATION",200,55,["USB_BARRIER",None,None,None,None,"CTRL_RX_TX","CTRL_POWER",None,None,None]),
            ("U3","ESP32_MODULE",335,55,["CTRL_RX_TX","CTRL_POWER","SAFE_FEEDBACK",None,None,"METER_IF","POWER_IF","LEASE_PULSE","SAFE_REQUEST","UI_LED_BEEP"]),
            ("U4","HARDWARE_GUARD",65,125,["STOP_NC","LEASE_PULSE","SAFE_REQUEST","SUPERVISOR","THERMAL_FAULT","SAFE_FEEDBACK","SOURCE_ALLOW","LOAD_ALLOW","EXCITE_ALLOW",None]),
            ("U5","METER_FRONTEND",200,125,["METER_IF","METER_PROTECTED","EXCITE_ALLOW",None,None,"SUPERVISOR","METER_OPEN_FB",None,None,None]),
            ("U6","POWER_BLOCK",335,125,["POWER_IF","ADAPTER_DC","SOURCE_ALLOW","METER_OPEN_FB",None,"SOURCE_OUTPUT","POWER_MONITOR",None,None,None]),
            ("U7","INPUT_GUARD_TBD",65,200,["METER_TERMINALS",None,None,None,None,"METER_PROTECTED","SUPERVISOR",None,None,None]),
            ("U8","LOAD_BLOCK",200,200,["POWER_IF","LOAD_TERMINALS","LOAD_ALLOW",None,None,"THERMAL_FAULT","LOAD_MONITOR",None,None,None]),
            ("U9","EXPANSION_ONLY",335,200,["METER_IF","POWER_IF",None,None,None,"RESERVED",None,None,None,None])]
    for ref,value,x,y,nets in blocks:
        sid=uid()
        lines += [f'(symbol (lib_id "GuidedProbe:Block") (at {x} {y} 0) (unit 1) (in_bom no) (on_board no) (dnp no) (uuid "{sid}")',
                  f'(property "Reference" "{ref}" (at {x} {y-17} 0) (effects (font (size 1.27 1.27))))',
                  f'(property "Value" "{value}" (at {x} {y-14.5} 0) (effects (font (size 1.27 1.27))))',
                  f'(instances (project "architecture" (path "/{rootid}" (reference "{ref}") (unit 1)))))']
        for n,net in enumerate(nets,1):
            left=n<=5; px=x+(-23.08 if left else 23.08); py=y-10.16+((n-1)%5)*5.08
            if net is None:
                lines.append(f'(no_connect (at {px} {py}) (uuid "{uid()}"))')
            else:
                ex=px+(-6 if left else 6)
                lines += [f'(wire (pts (xy {px} {py}) (xy {ex} {py})) (stroke (width 0) (type default)) (uuid "{uid()}"))',
                          f'(label "{esc(net)}" (at {ex} {py} 0) (effects (font (size 0.9 0.9)) (justify {"right" if left else "left"} bottom)) (uuid "{uid()}"))']
    lines += [f'(text "UNVERIFIED architecture: bus labels are logical interfaces, not pin-level wiring.\nNo footprints, component protection ratings, ERC validation or PCB layout.\n450 V / 470 uF protection feasibility remains BLOCKED." (at 25 252 0) (effects (font (size 1.5 1.5)) (justify left)) (uuid "{uid()}"))',')']
    out=ROOT/"hardware"; out.mkdir(exist_ok=True)
    (out/"architecture.kicad_sch").write_text("\n".join(lines),encoding="utf-8")
    (out/"README.md").write_text("# Hardware release status\n\nBLOCKED: no fabrication-ready schematic or PCB layout. architecture.kicad_sch is an editable logical block interconnection drawing with embedded generic symbols, not component pin-level wiring. It has not been opened/ERC-checked in KiCad in this environment. No Gerbers or drill files are supplied. Use ENGINEERING-REPORT.md for the circuit requirements and release gates.\n",encoding="utf-8")


def render_report(stem="ENGINEERING-REPORT"):
    report=(ROOT/f"{stem}.md").read_text(encoding="utf-8")
    body=markdown.markdown(report,extensions=["tables","fenced_code"])
    css='''body { font-family: sans-serif; font-size: 10pt; color: #1e2933; line-height: 1.35; }
h1 { font-size: 23pt; color: #133c50; } h2 { font-size: 16pt; color: #133c50; margin-top: 20pt; }
h3 { font-size: 12pt; color: #18556b; margin-top: 15pt; }
table { width: 100%; border-collapse: collapse; margin: 9pt 0; font-size: 8.4pt; }
th { background-color: #e3edf2; color: #133c50; } td, th { border: 0.5pt solid #bdcbd1; padding: 5pt; vertical-align: top; }
a { color: #12607e; } strong { color: #173b4a; } p { margin-bottom: 8pt; }
'''
    page='<!doctype html><html><head><meta charset="utf-8"><title>Guided Probe - Module 1</title><style>'+css+'</style></head><body>'+body+'</body></html>'
    (ROOT/f"{stem}.html").write_text(page,encoding="utf-8")
    story=fitz.Story(html=body,user_css=css)
    mediabox=fitz.paper_rect("a4")
    def rectfn(rect_num,filled):
        return mediabox,mediabox+(40,42,-40,-45),None
    doc=story.write_with_links(rectfn)
    for i,p in enumerate(doc):
        p.insert_text((40,824),f"Guided Probe | Engineering draft | NOT FOR FABRICATION | {i+1}/{len(doc)}",fontsize=8,color=(.25,.35,.4))
    doc.save(ROOT/f"{stem}.pdf")
    preview=ROOT/("review" if stem=="ENGINEERING-REPORT" else "review-reference"); preview.mkdir(exist_ok=True)
    # Contact sheet of every page, plus readable first/table pages.
    from PIL import Image,ImageOps,ImageDraw
    cols=4; thumbw=220; thumbh=320
    sheet=Image.new("RGB",(cols*thumbw,((len(doc)+cols-1)//cols)*thumbh),"#ccd5da")
    for i,p in enumerate(doc):
        pix=p.get_pixmap(matrix=fitz.Matrix(.35,.35))
        im=Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
        sheet.paste(im,(i%cols*thumbw,i//cols*thumbh))
        ImageDraw.Draw(sheet).text((i%cols*thumbw+4,i//cols*thumbh+300),str(i+1),fill="black")
        if i<3: p.get_pixmap(matrix=fitz.Matrix(1,1)).save(preview/f"page-{i+1}.png")
    sheet.save(preview/"all-pages.png")
    print(stem,"PDF pages:",len(doc))
    doc.close()


def bom_summary():
    with (ROOT/"BOM.csv").open(encoding="utf-8",newline="") as f: rows=list(csv.DictReader(f))
    lo=sum(int(r["Rough_PHP_line_low"]) for r in rows)
    hi=sum(int(r["Rough_PHP_line_high"]) for r in rows)
    (ROOT/"BOM-SUMMARY.md").write_text(f"# Cost optimization context - revision B\n\nVERIFIED owner policy: PHP 10,000-15,000 is an optimization target only. The production aspiration below PHP 5,000 is not an engineering gate. Continue correct design irrespective of the current allocation. No specifications reduced; no deviations approved.\n\nUNVERIFIED earlier commodity allocation: PHP {lo:,}-{hi:,}; it is neither the reference-grade BOM nor a complete workstation quote. Quantities already included. Alternatives overlap; do not sum all sourcing routes or double-count a module and its internal parts.\n\nREFERENCE-BOM.csv now defines component-group engineering needs and separate unverified reference-grade allocations. ALTERNATIVE-SOURCING.csv/html compares 216 routes for 12 functions and 24 groups. Costs exclude labour, qualification, freight and tax unless expressly stated. Used/recovered condition and availability are not verified.\n\nThe original commodity sum excludes 50MHz scope, generator and HV-guard qualification; those exclusions are cost-accounting gaps, not specification waivers or development blockers. No PCB fabrication service quote obtained or order placed.\n",encoding="utf-8")
    print("Budget estimate allocation:",lo,hi)


def artifact_files():
    for directory,folders,names in os.walk(ROOT):
        folders[:]=[name for name in folders if name not in ('.tooling','__pycache__')]
        for name in sorted(names):
            path=Path(directory)/name
            if path.suffix!='.zip':yield path


def manifest():
    entries=[]
    for f in sorted(artifact_files()):
        if f.is_file() and ".tooling" not in f.parts and "__pycache__" not in str(f) and f.name!="SHA256SUMS.txt" and f.suffix!=".zip":
            entries.append(hashlib.sha256(f.read_bytes()).hexdigest()+"  "+f.relative_to(ROOT).as_posix())
    (ROOT/"SHA256SUMS.txt").write_text("\n".join(entries)+"\n",encoding="utf-8")
    with zipfile.ZipFile(ROOT/"Guided-Probe-Module1-2026-12-07.zip","w",zipfile.ZIP_DEFLATED) as z:
        for f in artifact_files():
            if f.is_file() and ".tooling" not in f.parts and "__pycache__" not in str(f) and f.suffix!=".zip": z.write(f,"Guided-Probe-Module1-2026-12-07/"+f.relative_to(ROOT).as_posix())


def sourcing_view():
    with (ROOT/"ALTERNATIVE-SOURCING.csv").open(encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f))
    cells=[]
    for r in rows:
        cost="Not quoted / rejected" if not r["Estimate_PHP_low"] else f'PHP {int(r["Estimate_PHP_low"]):,}-{int(r["Estimate_PHP_high"]):,}'
        values=[r["Level"]+" "+r["ID"],r["Item"],r["Route"],r["Candidate"],r["Specifications"],r["Compatibility"],cost,r["Trade_off"],r["Validation_required"],r["Decision"]]
        cells.append('<tr data-level="'+html.escape(r["Level"],quote=True)+'" data-route="'+html.escape(r["Route"],quote=True)+'">'+''.join('<td>'+html.escape(v)+'</td>' for v in values)+f'<td><a href="{html.escape(r["Source_URL"],quote=True)}">Source</a></td></tr>')
    page='''<!doctype html><html><head><meta charset="utf-8"><title>Alternative sourcing - revision B</title><style>
body{font:15px system-ui;margin:24px;color:#173844;background:#f5f8fa}h1{font-size:25px}header{position:sticky;top:0;background:#f5f8fa;padding:12px 0}input,select{font:inherit;padding:8px;margin:4px}table{border-collapse:collapse;background:white;font-size:13px}th,td{padding:10px;border:1px solid #c6d2d9;min-width:150px;vertical-align:top}th{background:#dceaf0}td:nth-child(4),td:nth-child(5),td:nth-child(9){min-width:260px}aside{max-width:1100px;line-height:1.5}.scroll{overflow:auto;max-height:72vh}thead th{position:sticky;top:0}button{padding:8px}</style></head><body>
<header><h1>Alternative sourcing matrix - revision B</h1><aside>Engineering standard first. PHP 10,000-15,000 is an optimization target, not a rejection threshold. All prices are UNVERIFIED planning bands; no stock/used condition, qualification or procurement authorization is implied. Alternatives are not additive. A rejected route is recorded explicitly rather than presented as an equivalent.</aside>
<input id="q" placeholder="Search component, model, specification..." aria-label="Search">
<select id="level" aria-label="Level"><option value="">All levels</option><option>MODULE</option><option>COMPONENT_GROUP</option></select>
<select id="route" aria-label="Sourcing route"><option value="">All routes</option>'''+''.join('<option>'+html.escape(x)+'</option>' for x in ["OPEN_SOURCE","COMMERCIAL","LOWER_COST_EQUIVALENT","SECOND_HAND","RECOVERED_REPURPOSED","CUSTOM_PCBA"])+'''</select><span id="count"></span><p><a href="REFERENCE-STANDARD.html">Engineering standard</a> | <a href="REFERENCE-BOM.csv">Reference BOM</a> | <a href="ALTERNATIVE-SOURCING.csv">CSV matrix</a></p></header>
<div class="scroll"><table><thead><tr>'''+''.join('<th>'+x+'</th>' for x in ["ID","Function / component","Route","Candidate","Specifications","Compatibility","Estimated cost","Trade-offs","Validation","Decision","Evidence"])+'''</tr></thead><tbody>'''+''.join(cells)+'''</tbody></table></div>
<script>const fields=['q','level','route'].map(x=>document.getElementById(x));const rows=[...document.querySelectorAll('tbody tr')];function filter(){const [q,l,r]=fields.map(x=>x.value.toLowerCase());let n=0;for(const row of rows){const show=(!l||row.dataset.level.toLowerCase()===l)&&(!r||row.dataset.route.toLowerCase()===r)&&(!q||row.textContent.toLowerCase().includes(q));row.hidden=!show;if(show)n++;}document.getElementById('count').textContent=n+' / '+rows.length+' assessments';}fields.forEach(x=>x.addEventListener('input',filter));filter();</script></body></html>'''
    (ROOT/"ALTERNATIVE-SOURCING.html").write_text(page,encoding="utf-8")


if __name__=="__main__":
    from sourcing_catalog import write
    write(); diagram(); kicad_architecture(); render_report(); render_report("REFERENCE-STANDARD"); sourcing_view(); bom_summary(); manifest()
