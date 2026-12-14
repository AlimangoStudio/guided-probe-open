// Photo to probe guide (manual mode). Small, dependency-free.
'use strict';
const token=document.querySelector('meta[name="session-token"]').content;
const $=id=>document.getElementById(id);
let S=null,editing=null,placing=null,manualDraft={red:null,black:null},lastErr='';

// ---- pure helpers (tested in test_guide.cjs) ----
function normPoint(rect,clientX,clientY){
  if(!rect||!(rect.width>0)||!(rect.height>0))return null;
  const c=v=>Math.round(Math.min(1,Math.max(0,v))*10000)/10000;
  return {x:c((clientX-rect.left)/rect.width),y:c((clientY-rect.top)/rect.height)};
}
function markerPos(p){return {left:(p.x*100).toFixed(2)+'%',top:(p.y*100).toFixed(2)+'%'};}
const DIAL_ANGLE={dc_volts:-55,resistance:0,diode:35,continuity:65};
function dialSvg(kind){
  const a=(DIAL_ANGLE[kind]??0)*Math.PI/180,px=(110+34*Math.sin(a)).toFixed(1),py=(62-34*Math.cos(a)).toFixed(1);
  const mark=(k,label)=>{const b=(DIAL_ANGLE[k])*Math.PI/180,x=(110+52*Math.sin(b)).toFixed(1),y=(66-52*Math.cos(b)).toFixed(1);
    return `<text x="${x}" y="${y}" text-anchor="middle" font-size="13" font-weight="${k===kind?700:400}" fill="${k===kind?'#ffd166':'#cfd8dc'}">${label}</text>`;};
  return `<svg viewBox="0 0 220 170" width="220" height="170" role="img" aria-label="Meter dial set to ${kind}, red lead in V ohm socket, black lead in COM">`+
   `<rect x="4" y="4" width="212" height="162" rx="14" fill="#263238" stroke="#90a4ae"/>`+
   `<circle cx="110" cy="62" r="40" fill="#37474f" stroke="#cfd8dc" stroke-width="2"/>`+
   `<line x1="110" y1="62" x2="${px}" y2="${py}" stroke="#ffd166" stroke-width="6" stroke-linecap="round"/>`+
   mark('dc_volts','V⎓')+mark('resistance','Ω')+mark('diode','▶|')+mark('continuity','•)))')+
   `<circle cx="50" cy="140" r="11" fill="#455a64" stroke="#cfd8dc"/><text x="50" y="162" text-anchor="middle" font-size="10" fill="#cfd8dc">10A</text>`+
   `<circle cx="110" cy="140" r="11" fill="#111" stroke="#fff" stroke-width="3"/><text x="110" y="162" text-anchor="middle" font-size="10" fill="#fff">COM (black)</text>`+
   `<circle cx="170" cy="140" r="11" fill="#e53935" stroke="#fff" stroke-width="3"/><text x="170" y="162" text-anchor="middle" font-size="10" fill="#fff">VΩ (red)</text></svg>`;
}
const UNIT_LABEL={OHM:'Ω',KOHM:'kΩ',MOHM:'MΩ',V:'V',MV:'mV'};

// ---- network ----
async function act(body){
  const r=await fetch('/action',{method:'POST',headers:{'X-Session-Token':token,'Content-Type':'application/json'},body:JSON.stringify(body)});
  const s=await r.json();lastErr=r.ok?'':(s.error||'That did not work');render(s);return r.ok;
}
async function sendPhoto(f){
  if(!f)return;
  const r=await fetch('/photo',{method:'POST',headers:{'X-Session-Token':token,'X-Photo-Name':encodeURIComponent(f.name||'photo'),'Content-Type':f.type||'application/octet-stream'},body:f});
  editing=null;placing=null;render(await r.json());
}

// ---- view ----
function el(tag,text,cls){const e=document.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e;}
function btn(text,fn,cls){const b=el('button',text,cls);b.type='button';b.onclick=fn;return b;}
function show(id,on){$(id).hidden=!on;}
function drawMarkers(pairs){
  const layer=$('markers');layer.replaceChildren();
  for(const [color,p,label] of pairs){if(!p)continue;const m=el('div',null,'marker '+color);const pos=markerPos(p);m.style.left=pos.left;m.style.top=pos.top;
    m.title=label||'';m.appendChild(el('span',color==='red'?'RED':'BLACK'));layer.appendChild(m);}
  applyZoom(pairs);
}
// While reading, zoom the photo onto the two probe points so a beginner can see exactly where they are.
let zoomOff=false;
function zoomFor(red,black){
  if(!red||!black)return null;
  const d=Math.hypot(red.x-black.x,red.y-black.y),k=Math.max(1,Math.min(6,0.22/Math.max(d,0.001)));
  return {k,mx:(red.x+black.x)/2,my:(red.y+black.y)/2};
}
function applyZoom(pairs){
  const frame=$('frame'),btn=$('zoom-toggle'),reading=!!(S&&S.current);
  if(!frame||!frame.style)return;const kids=Array.from(($('markers')||{}).children||[]);
  const red=pairs.find(p=>p[0]==='red'),black=pairs.find(p=>p[0]==='black');
  const z=reading&&!zoomOff?zoomFor(red&&red[1],black&&black[1]):null;
  if(btn){btn.hidden=!reading;btn.textContent=zoomOff?'Zoom in on the probe points':'Show the whole board';}
  if(!z||z.k<=1.05){frame.style.transform='';frame.style.transformOrigin='';for(const m of kids)m.style.transform='';return;}
  frame.style.transformOrigin=`${z.mx*100}% ${z.my*100}%`;
  frame.style.transform=`translate(${(0.5-z.mx)*100}%,${(0.5-z.my)*100}%) scale(${z.k})`;
  for(const m of kids)m.style.transform=`scale(${1/z.k})`;
}
function activePairs(){
  if(!S)return [];
  // Reading: the image is the engine's hash-bound overlay; larger markers on top for a beginner.
  if(S.current)return [['red',S.current.red,S.current.red.label],['black',S.current.black,S.current.black.label]];
  if(editing==='discharge')return [['red',S.capacitor.red,'+'],['black',S.capacitor.black,'-']];
  if(editing==='manual')return [['red',manualDraft.red,'red'],['black',manualDraft.black,'black']];
  const c=S.checks.find(c=>c.id===editing);
  return c?[['red',c.red,c.red.label],['black',c.black,c.black.label]]:[];
}
function render(s){
  S=s;const msg=lastErr||s.error||'';$('error').textContent=msg;$('reading-error').textContent=msg; // an action error stays until the next action
 $('mode-note').textContent=s.mode_note;
  show('safety',s.status==='SAFETY');
  $('safety-list').replaceChildren(...s.safety.map(t=>el('li',t)));
  const hasPhoto=!!s.photo;show('photo-step',s.safety_ok&&!['READING','SUMMARY'].includes(s.status));show('demo-photo',s.demo_photo);
  show('board',hasPhoto);
  const img=$('board-img'),src=s.status==='READING'&&zoomOff?'/overlay.svg?'+s.current?.id+(s.history?.length||0):'/photo.png?'+(s.photo?.sha256||'');
  if(hasPhoto&&img.dataset.src!==src){img.src=src;img.dataset.src=src;}
  $('hash').textContent=hasPhoto?`Photo SHA-256 ${s.photo.sha256}. Markers are bound to this photo; a new photo clears them.`:'';
  const editingStage=hasPhoto&&['PHOTO_READY','CONFIRM'].includes(s.status);
  show('ai',editingStage&&!!s.provider&&!s.checks.some(c=>c.source!=='PLACED_BY_USER'));
  if(s.provider&&s.provider.name==='SAVED_GUIDE')$('consent-text').textContent='The checks for this photo come from a guide prepared earlier for this board. Nothing leaves this computer. The marker positions can still be wrong: confirm each one.';else if(s.provider)$('consent-text').textContent=`To suggest checks, this photo is sent to the AI provider (${s.provider.name==='OPENAI'?'OpenAI':'demo fixture, nothing leaves this computer'}). Only the photo and a fixed instruction are sent: no name, no file name, no location data. The answer is only a suggestion and can be wrong.`;
  $('ask-ai').disabled=s.proposing;const saved=s.provider&&s.provider.name==='SAVED_GUIDE';$('ask-ai').textContent=s.proposing?'Waiting for suggestions…':(saved?'Show the checks for this board':'Send this photo and suggest checks');if(saved)$('demo-photo').textContent='Use the saved board photo';
  show('confirm',editingStage);renderConfirm(s);
  show('reading',s.status==='READING');renderReading(s);
  show('summary',s.status==='SUMMARY');renderSummary(s);
  $('history').replaceChildren(...(s.history||[]).map(h=>el('div',`${h.step}: ${h.overload?'OL':h.value} ${h.overload?'':(h.unit==='OHM'?'Ω':h.unit)} · ${h.interpretation==='WITHIN_EXPECTED'?'as expected':'NOT as expected'} · typed by you`,'entry')));
  drawMarkers(activePairs());
  $('placing').textContent=placing?`Tap the photo where the ${placing.toUpperCase()} probe goes.`:'';
}
function renderConfirm(s){
  const cap=s.capacitor,box=$('cap-card');box.replaceChildren();
  box.appendChild(el('h3','First: the big capacitor'));
  if(cap.none_on_board)box.appendChild(el('p','You said this board has no big cylinder capacitor.'));
  else if(cap.red&&cap.black){box.appendChild(el('p',`Does the RED marker sit on the ${cap.red.label} and the BLACK marker on the ${cap.black.label}?`));
    const row=el('div',null,'row');row.append(btn(cap.decision==='CONFIRMED'?'Yes ✓':'Yes',()=>act({action:'decide',check_id:'discharge',decision:'CONFIRMED'})),btn('Move it',()=>startMove('discharge')),btn('Show',()=>{editing='discharge';render(S);}));box.appendChild(row);}
  else{box.appendChild(el('p','Tap "Place markers", then tap the + leg (red) and the - leg (black) of the big cylinder capacitor.'));box.appendChild(btn('Place markers',()=>startMove('discharge')));}
  const none=el('label');const cb=el('input');cb.type='checkbox';cb.checked=cap.none_on_board;cb.onchange=()=>act({action:'no_capacitor',value:cb.checked});none.append(cb,' This board has no big cylinder capacitor');box.appendChild(none);
  $('check-list').replaceChildren(...s.checks.map(c=>{
    const card=el('div',null,'check '+c.decision.toLowerCase()+(editing===c.id?' active':''));
    card.appendChild(el('h3',c.title));
    card.appendChild(el('p',c.source==='PLACED_BY_USER'?'Placed by you.':`Suggestion. The AI is ${Math.round((c.confidence??0)*100)}% sure the markers are right.`,'muted'));
    card.appendChild(el('p',`Does the RED marker sit on the ${c.red.label}, and the BLACK marker on the ${c.black.label}?`));
    const row=el('div',null,'row');
    row.append(btn(c.decision==='CONFIRMED'?'Yes ✓':'Yes',()=>act({action:'decide',check_id:c.id,decision:'CONFIRMED'})),btn('Move it',()=>startMove(c.id)),
      btn(c.decision==='SKIPPED'?'Skipped':'Skip',()=>act({action:'decide',check_id:c.id,decision:'SKIPPED'}),'ghost'),btn('Show',()=>{editing=c.id;render(S);},'ghost'));
    card.appendChild(row);card.onclick=e=>{if(e.target.tagName!=='BUTTON'){editing=c.id;render(S);}};return card;}));
  $('dropped').textContent=s.dropped.length?`${s.dropped.length} suggestion(s) were removed because they needed power or were not valid.`:'';
  const ready=s.checks.some(c=>c.decision==='CONFIRMED')&&!s.checks.some(c=>c.decision==='PENDING')&&(cap.none_on_board||cap.decision==='CONFIRMED');
  $('begin').disabled=!ready;
}
function startMove(id){editing=id;placing='red';if(id==='manual')manualDraft={red:null,black:null};render(S);}
function renderReading(s){
  const c=s.current;if(!c)return;
  $('step-title').textContent=c.title;$('step-why').textContent=c.why;
  $('dial').innerHTML=dialSvg(c.kind);
  $('setup-list').replaceChildren(...[c.meter_guide.red_socket,c.meter_guide.black_socket,c.meter_guide.dial,c.meter_guide.check_meter,c.meter_guide.unit_hint].map(t=>el('li',t)));
  $('probe-where').textContent=`Put the RED probe on the ${c.red.label}. Put the BLACK probe on the ${c.black.label}. Hold them still and read the screen.`;
  $('expect').textContent='The meter should show: '+c.expected_words;$('ol-help').textContent=c.meter_guide.screen;
  const unit=$('unit');if(unit.dataset.for!==c.id){unit.replaceChildren(...c.units.map(u=>{const o=el('option',UNIT_LABEL[u]);o.value=u;return o;}));unit.dataset.for=c.id;$('value').value='';}
  $('skip').hidden=!c.can_skip;
  $('discharge-wait').hidden=!s.discharge_wait;
  const last=(s.history||[]).at(-1),v=last&&(last.step==='discharge'?s.capacitor.verdict:s.checks.find(x=>x.id===last.step)?.verdict);
  $('verdict').textContent=v?'Last check: '+v.words:'';$('verdict').className=v?(v.ok?'ok':'bad'):'';
}
function renderSummary(s){
  const m=s.summary;if(!m)return;$('sum-head').textContent=m.headline;
  $('sum-failed').replaceChildren(...m.failed.map(f=>{const d=el('div',null,'check bad');d.append(el('h3',f.part.charAt(0).toUpperCase()+f.part.slice(1)),el('p',f.meaning),el('p',f.repair,'muted'));return d;}));
  $('sum-advice').textContent=m.advice;$('sum-closing').textContent=m.closing;
  $('sum-passed').textContent=m.passed.length?'Passed: '+m.passed.join('; '):'';$('sum-skipped').textContent=m.skipped.length?'Skipped: '+m.skipped.join('; '):'';
}

// ---- wiring ----
function wire(){
  $('safety-ok').onclick=()=>act({action:'safety_ack'});
  $('take-photo').onchange=e=>sendPhoto(e.target.files[0]).catch(report);
  $('choose-photo').onchange=e=>sendPhoto(e.target.files[0]).catch(report);
  $('demo-photo').onclick=()=>{editing=null;placing=null;act({action:'use_demo_photo'}).catch(report);};
  $('ask-ai').onclick=async()=>{try{if(await act({action:'consent',photo_sha256:S.photo.sha256}))await act({action:'propose'});}catch(e){report(e);}};
  $('manual-start').onclick=()=>startMove('manual');
  $('manual-add').onclick=()=>{if(!manualDraft.red||!manualDraft.black){report(Error('Tap the photo for the red and then the black probe first'));return;}
    act({action:'add_manual',template:$('manual-kind').value,red:{...manualDraft.red,label:$('manual-red').value||'red probe spot'},black:{...manualDraft.black,label:$('manual-black').value||'black probe spot'}}).then(ok=>{if(ok){manualDraft={red:null,black:null};editing=null;placing=null;}}).catch(report);};
  $('begin').onclick=()=>{editing=null;placing=null;act({action:'begin'}).catch(report);};
  $('enter').onclick=()=>act({action:'reading',step_id:S.current.id,text:$('value').value,unit:$('unit').value}).catch(report);
  $('ol').onclick=()=>act({action:'reading',step_id:S.current.id,overload:true}).catch(report);
  $('skip').onclick=()=>act({action:'skip',step_id:S.current.id}).catch(report);
  const frame=$('frame');
  $('zoom-toggle').onclick=()=>{zoomOff=!zoomOff;if(S)render(S);};
  frame.addEventListener('pointerdown',e=>{
    if(!placing||!S)return;const p=normPoint($('board-img').getBoundingClientRect(),e.clientX,e.clientY);if(!p)return;e.preventDefault();
    const which=placing;placing=which==='red'?'black':null;
    if(editing==='manual'){manualDraft[which]=p;render(S);return;}
    act({action:'move',check_id:editing,which,x:p.x,y:p.y}).catch(report);
  });
}
const report=e=>{lastErr=e.message;$('error').textContent=e.message;$('reading-error').textContent=e.message;};
async function poll(){try{const r=await fetch('/state');if(r.ok)render(await r.json());}catch(e){report(e);}setTimeout(poll,1000);}
if(typeof window!=='undefined'&&window.addEventListener){wire();poll();}
