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
// The starter meter face: manual range, 20 positions 18 degrees apart, OFF at the top, clockwise.
// Ids must match POSITIONS in probe_guide.py: Python decides the position, the page only draws it.
// The short text is what is printed beside each ring segment; the group symbol is printed once per group.
const KNOB=[['off','OFF','orange'],['vac600','600','white'],['vac200','200','white'],['hfe','hFE','white'],['bat','1.5V','white'],
  ['adc2m','2m','orange'],['adc20m','20m','orange'],['adc200m','200m','orange'],['a10','10A','orange'],['diode','▶| •)))','green'],
  ['ohm200','200','green'],['ohm2k','2k','green'],['ohm20k','20k','green'],['ohm200k','200k','green'],['ohm2m','2M','green'],
  ['vdc200m','200m','white'],['vdc2','2','white'],['vdc20','20','white'],['vdc200','200','white'],['vdc600','600','white']];
const COLOUR={white:'#f4f4f4',green:'#5fdc7e',orange:'#ffa726'},TARGET='#ffd400';
const GROUP_OF={vac600:'V~',vac200:'V~',adc2m:'A⎓',adc20m:'A⎓',adc200m:'A⎓',a10:'A⎓',diode:'Ω',ohm200:'Ω',ohm2k:'Ω',ohm20k:'Ω',ohm200k:'Ω',ohm2m:'Ω',
  vdc200m:'V⎓',vdc2:'V⎓',vdc20:'V⎓',vdc200:'V⎓',vdc600:'V⎓'};
const GROUP_SYMBOLS=[['V⎓',6,172,'white'],['V~',354,172,'white'],['Ω',6,448,'green'],['A⎓',354,448,'orange']];
const CX=180,CY=310,KNOB_R=80,RING_R=94;
function knobAngle(id){const i=KNOB.findIndex(k=>k[0]===id);return i<0?null:i*18;}
const polar=(deg,r)=>{const a=deg*Math.PI/180;return [+(CX+r*Math.sin(a)).toFixed(1),+(CY-r*Math.cos(a)).toFixed(1)];};
function arcPath(d1,d2,r){const [x1,y1]=polar(d1,r),[x2,y2]=polar(d2,r);return `M${x1} ${y1} A${r} ${r} 0 0 1 ${x2} ${y2}`;}
function knobLabel(k,i,on){
  const [id,text,col]=k,deg=i*18,sin=Math.sin(deg*Math.PI/180),fs=on?19:16,w=on?text.length*11.5+18:0,pad=on?9:4;
  const [px,py]=polar(deg,on?130:118);
  const anchor=sin>0.25?'start':sin<-0.25?'end':'middle',tx=anchor==='start'?px+pad:anchor==='end'?px-pad:px;
  const bx=anchor==='start'?tx-9:anchor==='end'?tx-w+9:tx-w/2;
  const badge=on?`<rect x="${bx.toFixed(1)}" y="${py-14}" width="${w}" height="28" rx="8" fill="#101820" stroke="${TARGET}" stroke-width="3.5"/>`:'';
  return `<g class="knob-label${on?' on':''}" data-pos="${id}" opacity="${on?1:0.45}">${badge}`+
    `<text x="${tx.toFixed(1)}" y="${py}" text-anchor="${anchor}" dominant-baseline="central" font-size="${fs}" font-weight="${on?800:700}" fill="${COLOUR[col]}" font-family="system-ui,sans-serif" xml:space="preserve">${text}</text></g>`;
}
function dialSvg(pos,lcd){
  const ang=knobAngle(pos);if(ang===null)return '';
  const target=KNOB[ang/18],on=GROUP_OF[pos];
  const ring=KNOB.map((k,i)=>`<path class="${k[0]===pos?'segment on':'segment'}" data-pos="${k[0]}" d="${arcPath(i*18-8,i*18+8,RING_R)}" stroke="${k[0]===pos?TARGET:COLOUR[k[2]]}" stroke-width="24" fill="none" opacity="${k[0]===pos?1:0.7}"/>`).join('');
  const names=GROUP_SYMBOLS.map(([g,x,y,c])=>`<text class="group-symbol" x="${x}" y="${y}" text-anchor="middle" dominant-baseline="central" font-size="26" font-weight="800" fill="${COLOUR[c]}" opacity="${g===on?1:0.45}">${g}</text>`).join('');
  const labels=KNOB.map((k,i)=>k[0]===pos?'':knobLabel(k,i,false)).join('')+knobLabel(target,ang/18,true);
  const left=lcd&&lcd.align==='left',lt=lcd?String(lcd.text).replace(/&/g,'&amp;').replace(/</g,'&lt;'):'';
  const screen=lcd?`<text x="${left?58:236}" y="96" text-anchor="${left?'start':'end'}" font-size="58" font-weight="700" font-family="ui-monospace,Consolas,monospace" fill="#22301f" xml:space="preserve">${lt}</text>`:'';
  const sock=(x,label,fill,ring)=>`<circle cx="${x}" cy="520" r="20" fill="${fill}" stroke="${ring}" stroke-width="4"/><circle cx="${x}" cy="520" r="7" fill="#000"/><text x="${x}" y="484" text-anchor="middle" font-size="15" font-weight="700" fill="#f4f4f4">${label}</text>`;
  return `<svg class="meter-face" viewBox="-30 0 420 640" role="img" data-position="${pos}" data-angle="${ang}" aria-label="Meter face: knob turned to ${target[1]} in the ${GROUP_OF[pos]||'OFF'} group, red lead in VΩmA, black lead in COM, not the 10A hole">`+
   `<rect x="-28" y="2" width="416" height="636" rx="34" fill="#f0a400"/><rect x="-16" y="14" width="392" height="612" rx="26" fill="#14181c"/>`+
   `<rect x="40" y="26" width="212" height="100" rx="8" fill="#c9d4b8" stroke="#050607" stroke-width="5"/>${screen}`+
   `<rect x="268" y="40" width="64" height="34" rx="8" fill="#39424a" stroke="#6d7479"/><text x="300" y="62" text-anchor="middle" font-size="14" font-weight="700" fill="#f4f4f4">HOLD</text>`+
   `<rect x="276" y="100" width="48" height="26" rx="5" fill="#0a0c0e" stroke="#6d7479"/>${[0,1,2,3,4,5].map(i=>`<circle cx="${286+i*7.5}" cy="113" r="2" fill="#6d7479"/>`).join('')}<text x="300" y="140" text-anchor="middle" font-size="10" fill="#a9b4bb">hFE</text>`+
   ring+names+labels+
   `<circle cx="${CX}" cy="${CY}" r="${KNOB_R}" fill="#c9ced2" stroke="#7c848a" stroke-width="3"/><circle cx="${CX}" cy="${CY}" r="${KNOB_R-10}" fill="none" stroke="#aab1b6" stroke-width="2"/>`+
   `<g class="pointer" transform="rotate(${ang} ${CX} ${CY})"><rect x="${CX-9}" y="${CY-70}" width="18" height="140" rx="6" fill="#15191c"/>`+
   `<path d="M${CX} ${CY-100} L${CX-12} ${CY-66} L${CX+12} ${CY-66} Z" fill="#15191c" stroke="#ffffff" stroke-width="2"/>`+
   `<line x1="${CX}" y1="${CY-8}" x2="${CX}" y2="${CY-62}" stroke="#ffffff" stroke-width="3" stroke-linecap="round"/></g>`+
   `<circle cx="${CX}" cy="${CY}" r="9" fill="#8d959b" stroke="#15191c" stroke-width="2"/>`+
   sock(70,'10A','#2a2f33','#8d959b')+sock(CX,'VΩmA','#2a2f33','#e53935')+sock(290,'COM','#2a2f33','#f4f4f4')+
   `<path d="M${CX} 540 C${CX} 590 150 596 150 632" stroke="#e53935" stroke-width="9" fill="none" stroke-linecap="round"/>`+
   `<path d="M290 540 C290 590 260 596 260 632" stroke="#050607" stroke-width="9" fill="none" stroke-linecap="round"/><path d="M290 540 C290 590 260 596 260 632" stroke="#f4f4f4" stroke-width="1.5" fill="none" stroke-dasharray="1 8"/>`+
   `<g class="not-this"><path d="M60 510 L80 530 M80 510 L60 530" stroke="#ff5252" stroke-width="5" stroke-linecap="round"/><text x="70" y="562" text-anchor="middle" font-size="12" font-weight="700" fill="#ff8a80">not this one</text></g>`+
   `<text x="${CX-34}" y="580" text-anchor="end" font-size="12" font-weight="700" fill="#ff8a80">RED</text><text x="232" y="580" font-size="12" font-weight="700" fill="#f4f4f4">BLACK</text></svg>`;
}
function tileHtml(t){const e=x=>String(x).replace(/&/g,'&amp;').replace(/</g,'&lt;');
  return `<div class="tile-note">Look for this on the knob</div><div class="tile-text" style="color:${COLOUR[t.colour]};border-color:${COLOUR[t.colour]}">${e(t.text)}</div><div class="tile-group" style="color:${COLOUR[t.colour]}">${e(t.colour)} ${e(t.group)} group</div>`;}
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
  const key=c.id+'|'+c.meter_position;
  if($('dial').dataset.key!==key){$('dial').innerHTML=dialSvg(c.meter_position,c.lcd);$('dial-tile').innerHTML=tileHtml(c.tile);$('dial').dataset.key=key;}
  $('dial-line').textContent=c.meter_guide.dial;$('dial-warn').textContent=c.meter_guide.warning;$('dial-other').textContent=c.meter_guide.other_meter;
  $('setup-list').replaceChildren(...[c.meter_guide.red_socket,c.meter_guide.black_socket,c.meter_guide.check_meter,c.meter_guide.unit_hint].map(t=>el('li',t)));
  $('probe-where').textContent=`How to do this check:\n1. Turn the knob to the yellow position shown on the meter above.\n2. Plug the leads in as drawn: red in the middle hole, black in the right hole.\n3. Touch the RED probe tip to the ${c.red.label}.\n4. Touch the BLACK probe tip to the ${c.black.label}.\n5. Hold both still for two seconds, read the meter screen, and type the number below.`;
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
