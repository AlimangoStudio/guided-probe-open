from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=ROOT/'software/visual/index.html';s=p.read_text(encoding='utf-8')
if 'id="expert-controls"' not in s:
    s=s.replace('<main>','<main><section class="card" id="expert-controls" style="grid-column:1/-1"><h2>Technician controls</h2><label>Test<select id="expert-test"></select></label><div class="expert-buttons"><button data-expert="PROCEED">Proceed</button><button data-expert="SKIP">Skip</button><button data-expert="RETEST">Retest</button><button data-expert="PREVIOUS">Previous test</button><button data-expert="MANUAL_OVERRIDE">Manual override</button><button data-expert="SUGGEST_ALTERNATIVE">Suggest alternative test</button></div><p id="sequence-status" class="muted"></p><div id="alternatives"></div><details><summary>Expert sequence audit</summary><div id="expert-audit"></div></details><label>Import original photograph<input id="import-photo" type="file" accept="image/jpeg,image/png"></label><p class="muted">JPEG/PNG originals are preserved; unverified photographs cannot acquire diagnostic probe markers.</p></section>')
    s=s.replace('</style>','.expert-buttons{display:flex;gap:10px;flex-wrap:wrap}.expert-buttons button{font-size:14px;padding:10px 14px}.alternative{border-left:3px solid #8ca5ba;padding:10px;margin:8px 0}#expert-controls select{max-width:600px}input[type=file]{display:block;margin:12px 0}</style>')
    p.write_text(s,encoding='utf-8')
p=ROOT/'software/visual/app.js';s=p.read_text(encoding='utf-8')
if 'function renderExpert' not in s:
    s=s.replace('function render(s){latest=s;','function render(s){latest=s;renderExpert(s);')
    s=s.replace("s.diagnostic_step_active?s.instruction:","(s.diagnostic_step_active||s.photo_review||s.case)?s.instruction:")
    s=s.replace("const imageKey=`${s.step}:${s.diagnostic_step_active}`;","const imageKey=`${s.photo_sha256}:${s.step}:${s.diagnostic_step_active}`;")
    s=s.replace("if(!selectionDirty){choices", "if(!selectionDirty && s.controls.instruments.some(i=>i.functions.length)){choices")
    s=s.replace("row.interpretation} ·", "row.interpretation}${row.current_evidence===false&&row.step!=='Manual measurement'?' [HISTORICAL / INVALIDATED]':''} ·")
    s+='''
function renderExpert(s){
 const seq=s.sequence||{revision:0,tests:[],events:[],alternatives:[],skipped:[]};
 choices(el('expert-test'),(seq.tests||[]).map(t=>t.id),id=>(seq.tests.find(t=>t.id===id)?.test_name||id));
 if(document.activeElement!==el('expert-test') && (seq.tests||[]).some(t=>t.id===s.step))el('expert-test').value=s.step;
 el('sequence-status').textContent=`Plan revision ${seq.revision} · Recommended: ${seq.recommended||'needs evidence/review'} · Skipped: ${seq.skipped.join(', ')||'none'}`;
 el('alternatives').replaceChildren(...(seq.alternatives||[]).map(t=>{const d=document.createElement('div');d.className='alternative';d.textContent=`Alternative: ${t.test_name}. ${t.why_this_test}`;return d;}));
 el('expert-audit').replaceChildren(...(seq.events||[]).map(e=>{const d=document.createElement('div');d.className='entry';d.textContent=`${e.action}: ${e.step} · ${e.status} · Invalidated: ${e.invalidated.join(', ')||'none'}`;return d;}));
 for(const b of document.querySelectorAll('[data-expert]'))b.disabled=!!s.photo_review||!!s.case||!(seq.tests||[]).length;
}
for(const b of document.querySelectorAll('[data-expert]'))b.onclick=()=>action('/expert',{request_id:crypto.randomUUID(),expected_revision:latest.controls.revision,expected_plan_revision:latest.sequence.revision,action:b.dataset.expert,step_id:el('expert-test').value}).catch(report);
el('import-photo').onchange=async()=>{const f=el('import-photo').files[0];if(!f)return;try{const r=await fetch('/photo',{method:'POST',headers:{'X-Session-Token':token,'X-Photo-Name':encodeURIComponent(f.name),'Content-Type':f.type||'application/octet-stream'},body:f});if(!r.ok)throw Error(await r.text());selectionDirty=false;render(await r.json());}catch(e){report(e);}};
'''
    p.write_text(s,encoding='utf-8')
