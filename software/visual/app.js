const token=document.querySelector('meta[name="session-token"]').content;
const el=id=>document.getElementById(id);let latest=null,previousImage=null,selectionDirty=false,draftRevision=null,expertSelectionDirty=false,expertPlanRevision=null;
async function action(path,body){const headers={'X-Session-Token':token};if(body)headers['Content-Type']='application/json';const r=await fetch(path,{method:'POST',headers,body:body?JSON.stringify(body):undefined});if(r.headers.get('Content-Type')?.includes('json')){const s=await r.json();render(s);if(!r.ok)throw Error(s.error||'Request rejected');return s;}if(!r.ok)throw Error(await r.text());}
function request(command){if(!latest)return;return action('/control',{request_id:crypto.randomUUID(),expected_revision:latest.controls.revision,...command});}
function choices(select,values,label){const old=select.value;select.replaceChildren(...values.map(v=>{const o=document.createElement('option');o.value=String(v);o.textContent=label?label(v):String(v);return o;}));if(values.map(String).includes(old))select.value=old;}
function rangeChoices(){const fn=el('function').value;choices(el('range'),['AUTO',...(latest?.controls.ranges[fn]||[])],v=>v==='AUTO'?'Automatic range':`${v} ${({'VOLT:DC':'V',RES:'ohm',CONT:'ohm',DIOD:'V',CAP:'F',ESR:'ohm',LOWR:'ohm',CLAMP:'A'})[fn]||''}`);}
function render(s){latest=s;renderExpert(s);el('status').textContent=s.status;el('mode').textContent=s.mode;el('target').textContent=s.test_name;el('instruction').textContent=(s.diagnostic_step_active||s.photo_review||s.case)?s.instruction:'AI recommendation paused; manual readings have no verified diagnostic probe markers.';el('why').textContent=s.why_this_test||'';el('why-card').hidden=!s.why_this_test;el('details-text').textContent=s.details||'No additional explanation for this step.';el('power').textContent=`Power state: ${s.power_state}`;el('value').textContent=s.value===null?'—':`${Number(s.value).toPrecision(6)} ${s.unit}`;el('expected').textContent=s.expected?`Expected: ${s.expected[0]}–${s.expected[1]} ${s.unit}`:'Manual measurement · no diagnostic expectation assigned';el('identity').textContent=s.instrument;el('hash').textContent=s.photo_sha256;el('error').textContent=s.error||'';el('start').disabled=s.controls.operating_mode!=='AI'||!['READY','AI_PAUSED'].includes(s.status);el('start').textContent=s.status==='AI_PAUSED'?'Resume AI test':'Start sequence';el('stop').disabled=!['MEASURING','MANUAL_MEASURING'].includes(s.status);el('badge').textContent=s.simulated?'SIMULATION · NO HARDWARE':'PHYSICAL · QUALIFICATION REQUIRED';el('operating-mode').value=s.controls.operating_mode;const setting=s.controls.setting;el('accepted-setting').textContent=`Acknowledged revision ${s.controls.revision} · ${s.controls.last_origin||'NONE'} · ${s.controls.phase}${setting?` · ${setting.instrument} / ${setting.function} / ${setting.requested_range} (${setting.effective_range})`:''}`;el('oled').textContent=s.controls.oled_lines.join('\n');
 if(!selectionDirty && s.controls.instruments.some(i=>i.functions.length)){choices(el('instrument'),s.controls.instruments.map(i=>i.id));const instrument=s.controls.instruments.find(i=>i.id===el('instrument').value);choices(el('function'),instrument?.functions||[]);el('function').value=setting?.function||s.mode;rangeChoices();el('range').value=String(setting?.requested_range||'AUTO');}
 const manual=s.controls.operating_mode==='MANUAL';for(const id of ['instrument','function','range','apply'])el(id).disabled=!manual;
 const imageKey=`${s.photo_sha256}:${s.step}:${s.diagnostic_step_active}`;if(previousImage!==imageKey){el('photo').src='/overlay.svg';previousImage=imageKey;el('details').open=false;}
 el('history').replaceChildren(...s.history.map(row=>{const d=document.createElement('div');d.className='entry';d.textContent=`${row.step}: ${row.value.toPrecision(6)} ${row.unit} · ${row.interpretation}${row.current_evidence===false&&row.step!=='Manual measurement'?' [HISTORICAL / INVALIDATED]':''} · ${row.operating_mode||'AI'}${row.simulated?' · SIMULATED':''}`;return d;}));}
const report=e=>el('error').textContent=e.message;
el('start').onclick=()=>action('/start').catch(report);el('stop').onclick=()=>action('/stop').catch(report);
el('operating-mode').onchange=()=>{selectionDirty=false;request({action:'MODE',mode:el('operating-mode').value}).catch(report);};
function markDirty(){if(!selectionDirty)draftRevision=latest.controls.revision;selectionDirty=true;}
el('function').onchange=()=>{markDirty();rangeChoices();};el('range').onchange=markDirty;el('instrument').onchange=()=>{markDirty();const i=latest.controls.instruments.find(i=>i.id===el('instrument').value);choices(el('function'),i?.functions||[]);rangeChoices();};
el('apply').onclick=()=>{const value=el('range').value;request({action:'SELECT',expected_revision:selectionDirty?draftRevision:latest.controls.revision,instrument:el('instrument').value,function:el('function').value,range:value==='AUTO'?'AUTO':Number(value)}).then(()=>selectionDirty=false).catch(e=>{selectionDirty=false;render(latest);report(e);});};
async function poll(){try{const r=await fetch('/state');if(!r.ok)throw Error('Connection failed');render(await r.json());}catch(e){report(e);el('start').disabled=true;el('apply').disabled=true;}setTimeout(poll,150);}poll();

function renderPowerPair(s){
 const p=s.power_telemetry;
 if(!p){el('power-pair-status').textContent='No correlated source telemetry received.';el('power-pair-values').textContent='';return;}
 const c=p.context,source=p.supply,meter=p.meter;
 el('power-pair-status').textContent=p.usable_for_diagnostic_context?'Current correlated readings':`Not usable as current diagnostic context: ${[...p.issues,...(p.current_evidence?[]:['HISTORICAL / EXPIRED'])].join(', ')}`;
 el('power-pair-values').textContent=[`Requested: ${c.requested_voltage_V} V / ${c.requested_current_limit_A} A limit`,
  `Applied readback: ${source.applied_voltage_V??'unknown'} V / ${source.applied_current_limit_A??'unknown'} A limit`,
  `Source measured: ${source.voltage_V} V / ${source.current_A} A`,
  `Source reports: ${source.output_state} / ${source.regulation}`,
  `Probe (${meter.target}): ${meter.value} ${meter.unit}`,
  `Acquisition span: ${(p.acquisition_span_s*1000).toFixed(1)} ms; simultaneous sampling unproven`,
  `Test: ${c.test_id}; plan revision: ${c.plan_revision}`].join('\n');
}
function renderExpert(s){
 renderPowerPair(s);
 const seq=s.sequence||{revision:0,tests:[],events:[],alternatives:[],skipped:[]};
 if(expertPlanRevision!==seq.revision){expertSelectionDirty=false;expertPlanRevision=seq.revision;}
 if(!(seq.tests||[]).some(t=>t.id===el('expert-test').value))expertSelectionDirty=false;
 choices(el('expert-test'),(seq.tests||[]).map(t=>t.id),id=>(seq.tests.find(t=>t.id===id)?.test_name||id));
 if(!expertSelectionDirty && (seq.tests||[]).some(t=>t.id===s.step))el('expert-test').value=s.step;
 el('sequence-status').textContent=`Plan revision ${seq.revision} · Recommended: ${seq.recommended||'needs evidence/review'} · Skipped: ${seq.skipped.join(', ')||'none'}`;
 el('alternatives').replaceChildren(...(seq.alternatives||[]).map(t=>{const d=document.createElement('div');d.className='alternative';d.textContent=`Alternative: ${t.test_name}. ${t.why_this_test}`;return d;}));
 el('expert-audit').replaceChildren(...(seq.events||[]).map(e=>{const d=document.createElement('div');d.className='entry';d.textContent=`${e.action}: ${e.step} · ${e.status} · Invalidated: ${e.invalidated.join(', ')||'none'}`;return d;}));
 for(const b of document.querySelectorAll('[data-expert]'))b.disabled=!!s.photo_review||!!s.case||!(seq.tests||[]).length;
}
el('expert-test').onchange=()=>{expertSelectionDirty=true;};
for(const b of document.querySelectorAll('[data-expert]'))b.onclick=()=>action('/expert',{request_id:crypto.randomUUID(),expected_revision:latest.controls.revision,expected_plan_revision:latest.sequence.revision,action:b.dataset.expert,step_id:el('expert-test').value}).catch(report);
el('import-photo').onchange=async()=>{const f=el('import-photo').files[0];if(!f)return;try{const r=await fetch('/photo',{method:'POST',headers:{'X-Session-Token':token,'X-Photo-Name':encodeURIComponent(f.name),'Content-Type':f.type||'application/octet-stream'},body:f});if(!r.ok)throw Error(await r.text());selectionDirty=false;render(await r.json());}catch(e){report(e);}};
