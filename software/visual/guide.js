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
function tileHtml(t,n){const e=x=>String(x).replace(/&/g,'&amp;').replace(/</g,'&lt;');
  return `<div class="tile-note">${n?'Check '+n+': l':'L'}ook for this on the knob</div><div class="tile-text" style="color:${COLOUR[t.colour]};border-color:${COLOUR[t.colour]}">${e(t.text)}</div><div class="tile-group" style="color:${COLOUR[t.colour]}">${e(t.colour)} ${e(t.group)} group</div>`;}
// Place overview labels so they do not overlap: first free spot among a few offsets, else the least bad; items need x,y (0..1) and label.
function layoutLabels(items,w,h){
  const spots=[[0,-26],[0,26],[48,-28],[-48,28],[48,28],[-48,-28],[0,-54],[0,54],[84,0],[-84,0],[84,-30],[-84,30]];
  const placed=[],out=[];
  for(const it of items){
    const bw=String(it.label).length*8.5+18,bh=22,cx=it.x*w,cy=it.y*h;let best=null,bestHit=1e9;
    for(const [dx,dy] of spots){
      const box={l:cx+dx-bw/2,r:cx+dx+bw/2,t:cy+dy-bh/2,b:cy+dy+bh/2};
      const hit=placed.filter(q=>box.l<q.r&&box.r>q.l&&box.t<q.b&&box.b>q.t).length;
      if(hit<bestHit){best={dx,dy,box};bestHit=hit;}if(!hit)break;
    }
    placed.push(best.box);out.push({dx:best.dx,dy:best.dy});
  }
  return out;
}
function fmtValue(v,unit){
  if(v==null)return '';const a=Math.abs(v),r=x=>String(+x.toPrecision(3));
  if(unit==='OHM')return a>=1e6?r(v/1e6)+' MΩ':a>=1e3?r(v/1e3)+' kΩ':r(v)+' Ω';
  return a<1&&a>0?r(v*1000)+' mV':r(v)+' V';
}
function resultText(r){
  if(r.status==='skipped')return 'skipped';
  if(r.ok===null||r.ok===undefined)return r.status==='current'?'now':'waiting';
  return (r.shown||(r.overload?'OL':fmtValue(r.value,r.unit)))+' · '+okWord(r.id,r.ok);
}
// Check 1 (stored charge) never says "OK": a low reading only unlocks the next checks, it does not clear the board.
// Colour of a result, from the server's tone. Check 1: 'caution' (amber) when under 5 V, 'stop' (red) otherwise;
// never the green 'ok' class. Without a tone (older state) the same rule is applied here.
function toneOf(r){if(!r||r.ok===null||r.ok===undefined)return null;const t=r.tone||(r.id==='discharge'?(r.ok?'caution':'stop'):(r.ok?'ok':'bad'));return r.id==='discharge'&&t==='ok'?'caution':t;}
function toneClass(r){const t=toneOf(r);return t==='ok'?' ok':t==='caution'?' caution':(t==='bad'||t==='stop')?' bad':'';}
function okWord(id,ok){return id==='discharge'?(ok?'under 5 V':'5 V or more'):(ok?'OK':'Not OK');}
function bannerText(s){
  const l=s&&s.last;if(!l)return '';
  const head=l.ok===null?`Check ${l.n}: skipped.`:`Check ${l.n}: ${okWord(l.id,l.ok)}. ${l.words}`;
  return head+(s.current&&s.current.n!==l.n?` Now check ${s.current.n}.`:'');
}
const UNIT_LABEL={OHM:'Ω',KOHM:'kΩ',MOHM:'MΩ',V:'V',MV:'mV'};

// ---- network ----
async function act(body){
  const r=await fetch('/action',{method:'POST',headers:{'X-Session-Token':token,'Content-Type':'application/json'},body:JSON.stringify(body)});
  const s=await r.json();lastErr=r.ok?'':(s.error||'That did not work');render(s);return r.ok;
}
async function sendPhoto(f,source){
  if(!f)return;
  const r=await fetch('/photo',{method:'POST',headers:{'X-Session-Token':token,'X-Photo-Name':encodeURIComponent(f.name||'photo'),'X-Photo-Source':source||'FILE_UPLOAD','Content-Type':f.type||'application/octet-stream'},body:f});
  editing=null;placing=null;render(await r.json());
}


// ---- camera: the ONLY place that touches getUserMedia ----
// Any camera the computer sees is just a source. A later source (an Android camera app) plugs in behind the same few calls:
// sources() -> [{id,label}], start(id) -> stream, takeStill(video) -> {blob,...}, stop(). Video only: audio is never requested.
const FOCUS_BLUR_MAX=60;        // Laplacian variance of a 640 px grey copy: below this the photo is blurry
const STILL_MIN_LONG_SIDE=1600; // pixels on the long side: below this the photo is small for reading part markings
const GREY_LONG_SIDE=640;
const CAMERA_KEY='gp.camera';
const CAMERA_PROBLEMS={
  none:'No camera found. Plug in a webcam, then press "Use the camera" again, or choose a file below.',
  blocked:'The browser blocked the camera. Click the camera icon in the address bar, choose Allow, then press "Use the camera" again.',
  busy:'The camera is busy in another program. Close that program (a video call or camera app), then press "Use the camera" again.',
  unplugged:'The camera was unplugged. Plug it back in, then press "Use the camera" again.',
  other:'The camera could not start. Press "Use the camera" again, or choose a file below.'};
function cameraProblem(err){
  const n=err&&err.name;
  if(n==='NotAllowedError'||n==='SecurityError')return 'blocked';
  if(n==='NotFoundError'||n==='DevicesNotFoundError'||n==='OverconstrainedError')return 'none';
  if(n==='NotReadableError'||n==='TrackStartError'||n==='AbortError')return 'busy';
  return 'other';
}
function laplacianVariance(grey,w,h){
  if(w<3||h<3)return 0;let n=0,sum=0,sq=0;
  for(let y=1;y<h-1;y++)for(let x=1;x<w-1;x++){const i=y*w+x,l=grey[i-1]+grey[i+1]+grey[i-w]+grey[i+w]-4*grey[i];sum+=l;sq+=l*l;n++;}
  const mean=sum/n;return sq/n-mean*mean;
}
function judgeStill(width,height,variance){
  const blurry=variance<FOCUS_BLUR_MAX,small=Math.max(width,height)<STILL_MIN_LONG_SIDE,say=[];
  if(blurry)say.push('The photo is blurry. Hold the camera still, move it a little further from the board, and add light.');
  if(small)say.push(`The photo is small (${width} x ${height}). Use a camera that gives at least ${STILL_MIN_LONG_SIDE} pixels on the long side, or move the board closer so it fills the picture.`);
  return {blurry,small,ok:!blurry&&!small,advice:say.join(' ')};
}
function fmtClock(sec){const m=Math.floor(sec/60),s=Math.floor(sec%60);return String(m).padStart(2,'0')+':'+String(s).padStart(2,'0');}
function createCamera(env){
  let stream=null,current=null;
  const store={get(){try{return env.storage?env.storage.getItem(CAMERA_KEY):null;}catch(e){return null;}},set(v){try{if(env.storage)env.storage.setItem(CAMERA_KEY,v);}catch(e){}}};
  const stop=()=>{if(stream)for(const t of stream.getTracks())t.stop();stream=null;};
  return {
    available:()=>!!(env.mediaDevices&&env.mediaDevices.getUserMedia),
    remembered:()=>store.get(),
    current:()=>current,
    async sources(){
      if(!env.mediaDevices||!env.mediaDevices.enumerateDevices)return [];
      return (await env.mediaDevices.enumerateDevices()).filter(d=>d.kind==='videoinput').map((d,i)=>({id:d.deviceId,label:d.label||('Camera '+(i+1))}));
    },
    async start(id){
      stop();const video={width:{ideal:4096},height:{ideal:2160}};
      const ask=async v=>env.mediaDevices.getUserMedia({audio:false,video:v});
      try{stream=await ask(id?{...video,deviceId:{exact:id}}:video);}
      catch(e){if(id&&(e.name==='OverconstrainedError'||e.name==='NotFoundError'))stream=await ask(video);else throw e;} // a remembered camera may be gone
      const t=stream.getVideoTracks()[0],st=t.getSettings?t.getSettings():{};
      current=st.deviceId||id||null;if(current)store.set(current);
      if(t.addEventListener)t.addEventListener('ended',()=>{if(env.onEnded)env.onEnded();});
      return stream;
    },
    stop,
    stream:()=>stream,
    // The still at the highest resolution the device gives: ImageCapture first, else the video frame at its NATIVE size (never the CSS size).
    async takeStill(video){
      const track=stream&&stream.getVideoTracks()[0];
      if(env.ImageCapture&&track){try{const blob=await new env.ImageCapture(track).takePhoto();if(blob&&blob.size)return {blob,method:'ImageCapture'};}catch(e){}}
      const w=video.videoWidth,h=video.videoHeight;if(!w||!h)throw Object.assign(new Error('The camera has no picture yet'),{name:'NotReadableError'});
      const c=env.makeCanvas(w,h);c.getContext('2d').drawImage(video,0,0,w,h);
      return {blob:await env.canvasToBlob(c,'image/jpeg',0.95),method:'canvas',width:w,height:h};
    },
    // Pixel size and focus score of a still (variance of a Laplacian on a downscaled grey copy).
    async inspect(blob){
      const d=await env.decode(blob,GREY_LONG_SIDE);
      return {width:d.width,height:d.height,variance:laplacianVariance(d.grey,d.w,d.h)};
    },
  };
}
function createRecorder(env){
  let rec=null,chunks=[],started=0,info=null,finish=null;
  const pick=()=>{const M=env.MediaRecorder;if(!M||!M.isTypeSupported)return undefined;return ['video/webm;codecs=vp9','video/webm;codecs=vp8','video/webm','video/mp4'].find(t=>M.isTypeSupported(t));};
  return {
    supported:()=>!!env.MediaRecorder,
    active:()=>!!rec,
    info:()=>info,
    elapsed:()=>rec?(env.now()-started)/1000:0,
    start(stream,meta){
      const mime=pick();rec=new env.MediaRecorder(stream,mime?{mimeType:mime}:undefined);chunks=[];started=env.now();info=meta;
      rec.ondataavailable=e=>{if(e.data&&e.data.size)chunks.push(e.data);};
      rec.onstop=()=>{const r=rec;rec=null;const f=finish;finish=null;if(f)f({blob:new env.Blob(chunks,{type:(r&&r.mimeType)||mime||'video/webm'}),seconds:(env.now()-started)/1000,info});};
      rec.start(1000);
    },
    stop(){return new Promise(res=>{if(!rec){res(null);return;}finish=res;rec.stop();});},
    discard(){if(rec){finish=null;rec.onstop=null;try{rec.stop();}catch(e){}rec=null;}},
  };
}
function browserEnv(){
  return {mediaDevices:navigator.mediaDevices,ImageCapture:window.ImageCapture,MediaRecorder:window.MediaRecorder,Blob:window.Blob,now:()=>Date.now(),
    storage:(()=>{try{return window.localStorage;}catch(e){return null;}})(),
    makeCanvas:(w,h)=>{const c=document.createElement('canvas');c.width=w;c.height=h;return c;},
    canvasToBlob:(c,type,q)=>new Promise(res=>c.toBlob(res,type,q)),
    onEnded:()=>cameraEnded(),
    async decode(blob,longSide){
      const bmp=await createImageBitmap(blob),k=Math.min(1,longSide/Math.max(bmp.width,bmp.height)),w=Math.max(1,Math.round(bmp.width*k)),h=Math.max(1,Math.round(bmp.height*k));
      const c=document.createElement('canvas');c.width=w;c.height=h;const x=c.getContext('2d');x.drawImage(bmp,0,0,w,h);
      const px=x.getImageData(0,0,w,h).data,grey=new Float32Array(w*h);
      for(let i=0;i<w*h;i++)grey[i]=0.299*px[i*4]+0.587*px[i*4+1]+0.114*px[i*4+2];
      const out={width:bmp.width,height:bmp.height,grey,w,h};if(bmp.close)bmp.close();return out;
    }};
}
let camera=null,recorder=null,liveOn=false,recTimer=null;
const cam=()=>camera||(camera=createCamera(typeof window!=='undefined'?browserEnv():{}));
const rec=()=>recorder||(recorder=createRecorder(typeof window!=='undefined'?browserEnv():{}));
function camProblem(kind,where){const id=where==='live'?'live-problem':'cam-problem',p=$(id);p.textContent=kind?CAMERA_PROBLEMS[kind]:'';p.hidden=!kind;p.dataset.kind=kind||'';}
function cameraEnded(){ // the device went away mid-use
  if(rec().active())stopRecording();
  cam().stop();$('cam-live').hidden=true;$('cam-review').hidden=true;camProblem('unplugged','photo');
  if(liveOn){liveOn=false;showLive();camProblem('unplugged','live');}
}
async function listSources(){
  const sel=$('cam-select'),list=await cam().sources();
  sel.replaceChildren(...list.map(x=>{const o=el('option',x.label);o.value=x.id;return o;}));
  sel.value=cam().current()||(list[0]&&list[0].id)||'';sel.hidden=list.length<2;
}
async function openCamera(id){
  camProblem(null,'photo');
  try{
    const stream=await cam().start(id||cam().remembered());
    $('cam-video').srcObject=stream;$('cam-live').hidden=false;$('cam-review').hidden=true;$('cam-open').hidden=true;
    await listSources();
  }catch(e){camProblem(cameraProblem(e),'photo');$('cam-live').hidden=true;$('cam-open').hidden=false;}
}
let stillBlob=null,stillUrl=null;
async function takeStill(){
  try{
    const r=await cam().takeStill($('cam-video'));stillBlob=r.blob;
    if(stillUrl&&URL.revokeObjectURL)URL.revokeObjectURL(stillUrl);stillUrl=URL.createObjectURL(r.blob);$('cam-still').src=stillUrl;
    $('cam-live').hidden=true;$('cam-review').hidden=false;$('cam-advice').textContent='Checking the photo…';
    const info=await cam().inspect(r.blob),j=judgeStill(info.width,info.height,info.variance);
    $('cam-advice').textContent=j.ok?`Looks sharp enough (${info.width} x ${info.height}).`:j.advice+' You can still use it.';
    $('cam-advice').className=j.ok?'muted':'amber-text';
  }catch(e){camProblem(cameraProblem(e),'photo');}
}
async function useStill(){
  if(!stillBlob)return;const f=new File([stillBlob],'camera-still.jpg',{type:stillBlob.type||'image/jpeg'});
  cam().stop();$('cam-review').hidden=true;$('cam-open').hidden=false;stillBlob=null;
  await sendPhoto(f,'CAMERA_STILL');
}
function takeAgain(){stillBlob=null;$('cam-review').hidden=true;$('cam-live').hidden=false;}
// Live view in the board frame (reading and result steps): the photo is swapped for the camera, no markers on it.
function showLive(){
  $('frame-clip').hidden=liveOn;$('live-video').hidden=!liveOn;$('live-note').hidden=!liveOn;$('rec-btn').hidden=!liveOn;
  $('live-toggle').textContent=liveOn?'Back to the photo':'Live camera';if(!liveOn)camProblem(null,'live');
}
async function toggleLive(){
  if(liveOn){if(rec().active())await stopRecording();liveOn=false;cam().stop();$('live-video').srcObject=null;showLive();if(S)render(S);return;}
  camProblem(null,'live');
  try{const stream=await cam().start(cam().remembered());$('live-video').srcObject=stream;liveOn=true;showLive();}
  catch(e){camProblem(cameraProblem(e),'live');}
}
function tickRec(){
  if(!rec().active()){recTimer=null;return;}
  $('rec-indicator').textContent='● Recording '+fmtClock(rec().elapsed());recTimer=setTimeout(tickRec,1000);
}
function startRecording(){
  const st=cam().stream();if(!st||!rec().supported())return;
  rec().start(st,{check:S&&S.current?S.current.n:null,attempt:S?S.attempt:1});
  $('rec-btn').textContent='Stop';$('rec-indicator').hidden=false;$('rec-indicator').textContent='● Recording 00:00';tickRec();
}
async function stopRecording(){
  const out=await rec().stop();$('rec-btn').textContent='Record';$('rec-indicator').hidden=true;
  if(!out)return;
  const cap=((S&&S.max_recording_mb)||200)*1048576;
  if(out.blob.size>cap){lastErr=`That recording is bigger than ${cap/1048576} MB. Record a shorter clip.`;if(S)render(S);return;}
  const r=await fetch('/recording',{method:'POST',headers:{'X-Session-Token':token,'Content-Type':out.blob.type||'video/webm','X-Duration':String(Math.round(out.seconds)),'X-Check':out.info&&out.info.check?String(out.info.check):''},body:out.blob});
  const s=await r.json();lastErr=r.ok?'':(s.error||'The recording could not be saved');render(s);
}
function leavePage(){if(recorder)recorder.discard();if(camera)camera.stop();} // leaving the page: stop recording and let go of the camera
function renderLive(s){
  const can=!!(s.current||suspectList(s).length);
  $('live-toggle').hidden=!can||!cam().available();
  if(liveOn&&!can){liveOn=false;cam().stop();showLive();}
  if(!liveOn&&s.status==='READING'&&cam().stream&&cam().stream())cam().stop(); // the photo step is over: release the camera
  // a recording stops by itself when the checks end or a new attempt starts
  if(rec().active()&&(!['READING','SUMMARY'].includes(s.status)||(rec().info()&&rec().info().attempt!==s.attempt)))stopRecording();
  const vids=s.videos||[],box=$('videos');box.hidden=!vids.length;
  box.replaceChildren(...vids.map(v=>el('div',`Video ${v.n}: ${v.check?'check '+v.check:'result screen'}, attempt ${v.attempt}, ${Math.floor(v.seconds/60)}:${String(v.seconds%60).padStart(2,'0')}`,'video-row')));
}

// ---- view ----
function el(tag,text,cls){const e=document.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e;}
function btn(text,fn,cls){const b=el('button',text,cls);b.type='button';b.onclick=fn;return b;}
function show(id,on){$(id).hidden=!on;}
function drawMarkers(pairs){
  const layer=$('markers');layer.replaceChildren();
  for(const [color,p,label,text] of pairs){if(!p)continue;const m=el('div',null,'marker '+color);const pos=markerPos(p);m.style.left=pos.left;m.style.top=pos.top;
    m.title=label||'';m.appendChild(el('span',text||(color==='red'?'RED':'BLACK')));layer.appendChild(m);}
  applyZoom(pairs);
}
// Whole-board view: every check's points at once, numbered; the current one bright, done ones ticked or crossed, the rest dim.
function drawOverview(list){
  const layer=$('markers');layer.replaceChildren();
  const fr=$('frame'),w=fr.offsetWidth||600,h=fr.offsetHeight||400; // layout size: a zoom transform must not change it
  const sorted=list.slice().sort((a,b)=>a.y-b.y||a.x-b.x),spots=layoutLabels(sorted,w,h);
  sorted.forEach((g,i)=>{
    const m=el('div',null,`marker ov ${g.kind} ${g.state}`),pos=markerPos(g),{dx,dy}=spots[i];
    m.style.left=pos.left;m.style.top=pos.top;m.title=g.numbers.map((n,k)=>n+': '+g.titles[k]).join(' | ');
    const tick=g.state==='ok'?' ✓':g.state==='bad'?' ✗':'',label=el('span',g.label+tick);
    label.style.left=(15+dx)+'px';label.style.top=(15+dy)+'px';label.style.bottom='auto';label.style.transform='translate(-50%,-50%)';
    if(dx||dy){const len=Math.hypot(dx,dy),ln=el('i',null,'leader');ln.style.width=len+'px';ln.style.transform=`rotate(${Math.atan2(dy,dx)}rad)`;m.appendChild(ln);}
    m.appendChild(label);m.onclick=()=>{$('placing').textContent=g.numbers.map((n,k)=>`Check ${n}: ${g.titles[k]}`).join(' · ');};
    layer.appendChild(m);
  });
  applyZoom([]);
}
const isTap=(a,b)=>Math.hypot(b.x-a.x,b.y-a.y)<8&&b.t-a.t<400;
let hintDone=false;
function canToggleZoom(){return !!(S&&(S.current||suspectList(S).length)&&!placing);}
function toggleZoom(){if(!canToggleZoom())return;zoomOff=!zoomOff;hintDone=true;render(S);}
// While reading, zoom the photo onto the two probe points so a beginner can see exactly where they are.
let zoomOff=false;
function zoomFor(red,black){
  if(!red||!black)return null;
  const d=Math.hypot(red.x-black.x,red.y-black.y),k=Math.max(1,Math.min(6,0.22/Math.max(d,0.001)));
  return {k,mx:(red.x+black.x)/2,my:(red.y+black.y)/2};
}
function applyZoom(pairs){
  const frame=$('frame'),btn=$('zoom-toggle'),sus=S?suspectList(S):[],reading=!!(S&&S.current);
  if(!frame||!frame.style)return;const kids=Array.from(($('markers')||{}).children||[]);
  const red=pairs.find(p=>p[0]==='red'),black=pairs.find(p=>p[0]==='black');
  let z=null;
  if(!zoomOff){if(sus.length)z=suspectZoom(sus[Math.min(suspectSel,sus.length-1)]);else if(reading)z=zoomFor(red&&red[1],black&&black[1]);}
  const can=reading||sus.length>0,hint=$('zoom-hint'),aim=zoomOff?'Zoom in on '+(sus.length?'the suspect part':'the probe points'):'Show the whole board';
  frame.className=can?(zoomOff?'zoomable out':'zoomable'):'';
  if(frame.setAttribute){if(can){frame.setAttribute('role','button');frame.setAttribute('tabindex','0');frame.setAttribute('aria-label',aim+' (tap the picture)');}
    else{frame.removeAttribute('role');frame.removeAttribute('tabindex');frame.removeAttribute('aria-label');}}
  if(hint){hint.hidden=!(can&&!hintDone&&!placing)||liveOn;hint.textContent=zoomOff?'Tap the picture to zoom in':'Tap the picture to zoom out';}
  if(btn){btn.hidden=!(reading||sus.length>0)||liveOn;btn.textContent=zoomOff?(sus.length?'Zoom in on the suspect part':'Zoom in on the probe points'):'Show the whole board';}
  if(!z||z.k<=1.05){frame.style.transform='';frame.style.transformOrigin='';for(const m of kids)m.style.transform='';return;}
  frame.style.transformOrigin=`${z.mx*100}% ${z.my*100}%`;
  frame.style.transform=`translate(${(0.5-z.mx)*100}%,${(0.5-z.my)*100}%) scale(${z.k})`;
  for(const m of kids)m.style.transform=`scale(${1/z.k})`;
}
// Summary: the suspect parts, ringed on the photo. A failed check without a part marker rings its two probe points instead.
let suspectSel=0;
function suspectList(s){return (s&&s.status==='SUMMARY'&&s.summary&&s.summary.suspects)||[];}
function suspectZoom(su){
  if(su.marker)return {k:3,mx:su.marker.x,my:su.marker.y};
  const [a,b]=su.fallback_points;return zoomFor(a,b);
}
function ringAt(p,cls,text){
  const m=el('div',null,'marker ring '+cls),pos=markerPos(p);m.style.left=pos.left;m.style.top=pos.top;
  if(text)m.appendChild(el('span',text));return m;
}
function drawSuspects(s){
  const list=suspectList(s),layer=$('markers');layer.replaceChildren();
  const multi=list.length>1;
  const pick=i=>()=>{suspectSel=i;zoomOff=false;render(S);};
  if(zoomOff){
    for(const g of s.overview||[]){const m=el('div',null,`marker ov ${g.kind} waiting`),pos=markerPos(g);m.style.left=pos.left;m.style.top=pos.top;layer.appendChild(m);}
    list.forEach((su,i)=>{
      const pts=su.marker?[su.marker]:su.fallback_points;
      pts.forEach(p=>{const m=ringAt(p,'all',su.letter);m.onclick=pick(i);layer.appendChild(m);});
    });
  }else{
    const i=Math.min(suspectSel,list.length-1),su=list[i];
    if(su.marker)layer.appendChild(ringAt(su.marker,'one',(multi?su.letter+' · ':'')+'LIKELY FAULTY PART: '+su.part));
    else su.fallback_points.forEach((p,k)=>layer.appendChild(ringAt(p,'one',k===0?(multi?su.letter+' · ':'')+'The fault is between these two points':'')));
  }
  const chips=$('suspect-chips');
  if(chips)chips.replaceChildren(...(multi?list.map((su,i)=>{const b=btn(su.letter,pick(i),i===suspectSel&&!zoomOff?'':'ghost');b.title=su.part;b.setAttribute&&b.setAttribute('aria-label','Show suspect '+su.letter+': '+su.part);return b;}):[]));
  applyZoom([]);
}
function activePairs(){
  if(!S)return [];
  // Reading: the image is the engine's hash-bound overlay; larger markers on top for a beginner.
  if(S.current)return [['red',S.current.red,S.current.red.label,S.current.n+' RED'],['black',S.current.black,S.current.black.label,S.current.n+' BLACK']];
  if(editing==='discharge')return [['red',S.capacitor.red,'+'],['black',S.capacitor.black,'-']];
  if(editing==='manual')return [['red',manualDraft.red,'red'],['black',manualDraft.black,'black']];
  const c=S.checks.find(c=>c.id===editing);
  return c?[['red',c.red,c.red.label],['black',c.black,c.black.label]]:[];
}
function render(s){
  S=s;const msg=lastErr||s.error||'';$('error').textContent=msg;$('reading-error').textContent=msg; // an action error stays until the next action
 $('mode-note').textContent=s.mode_note;
  show('sim-badge',!!s.simulated);if(s.simulated_note)$('sim-badge').title=s.simulated_note;
  show('safety',s.status==='SAFETY');
  $('safety-list').replaceChildren(...s.safety.map(t=>el('li',t)));
  const hasPhoto=!!s.photo;show('photo-step',s.safety_ok&&!['READING','SUMMARY'].includes(s.status));show('demo-photo',s.demo_photo);
  show('board',hasPhoto);
  const img=$('board-img'),src=s.status==='READING'&&zoomOff?'/overlay.svg?'+s.current?.id+(s.history?.length||0):'/photo.png?'+(s.photo?.sha256||'');
  if(hasPhoto&&img.dataset.src!==src){img.src=src;img.dataset.src=src;}
  $('hash').textContent=hasPhoto?`Photo SHA-256 ${s.photo.sha256}. Source: ${s.photo.source==='CAMERA_STILL'?'camera still':'file'}. Markers are bound to this photo; a new photo clears them.`:'';
  const editingStage=hasPhoto&&['PHOTO_READY','CONFIRM'].includes(s.status);
  show('ai',editingStage&&!!s.provider&&!s.checks.some(c=>c.source!=='PLACED_BY_USER'));
  if(s.provider&&s.provider.name==='SAVED_GUIDE')$('consent-text').textContent='The checks for this photo come from a guide prepared earlier for this board. Nothing leaves this computer. The marker positions can still be wrong: confirm each one.';else if(s.provider)$('consent-text').textContent=`To suggest checks, this photo is sent to the AI provider (${s.provider.name==='OPENAI'?'OpenAI':'demo fixture, nothing leaves this computer'}). Only the photo and a fixed instruction are sent: no name, no file name, no location data. The answer is only a suggestion and can be wrong.`;
  $('ask-ai').disabled=s.proposing;const saved=s.provider&&s.provider.name==='SAVED_GUIDE';$('ask-ai').textContent=s.proposing?'Waiting for suggestions…':(saved?'Show the checks for this board':'Send this photo and suggest checks');if(saved)$('demo-photo').textContent='Use the saved board photo';
  show('confirm',editingStage);renderConfirm(s);
  $('main').dataset.status=s.status;show('step-bar',s.status==='READING'&&!!s.current);
  show('reading',s.status==='READING');renderReading(s);
  show('summary',s.status==='SUMMARY');renderSummary(s);
  show('results',!!(s.results&&s.results.length));renderResults(s);renderLive(s);
  if(s.current&&zoomOff&&s.overview&&s.overview.length)drawOverview(s.overview);else if(suspectList(s).length)drawSuspects(s);else drawMarkers(activePairs());
  if($('suspect-chips')&&!suspectList(s).length)$('suspect-chips').replaceChildren();
  $('placing').textContent=placing?`Tap the photo where the ${placing.toUpperCase()} probe goes.`:'';
}
const ordinal=n=>n+(['th','st','nd','rd'][(n%100>10&&n%100<14)?0:Math.min(n%10,4)%4]||'th');
function renderResults(s){
  const rows=s.results||[],box=$('history');
  $('start-over').hidden=s.status!=='READING';$('results-attempt').textContent=s.attempt>1?`attempt ${s.attempt}`:'';
  if(!rows.length){box.textContent='None yet.';return;}
  const earlier=(s.attempts||[]).slice(0,-1).slice(-3);  // the last three earlier attempts, oldest first
  const out=[];
  if(earlier.length){const h=el('div',null,'res-row res-head');h.append(el('b','','res-n'),el('span','','res-title'),
    ...earlier.map((a,i)=>el('span',ordinal(a.attempt),'res-prev'+(i<earlier.length-1?' old':''))),el('span','now','res-val'));out.push(h);}
  for(const r of rows){
    const one=r.id==='discharge';  // check 1: never a green pass, and a high reading is STOP, not "not sure"
    const d=el('div',null,'res-row '+r.status+toneClass(r)+(r.differs&&!one?' differs':''));
    const prev=earlier.map((a,i)=>{const p=a.results.find(x=>x.id===r.id),done=p&&p.ok!==null&&p.ok!==undefined;
      return el('span',done?(p.shown||(p.overload?'OL':fmtValue(p.value,p.unit))):'–','res-prev'+(done?(p.ok?(r.id==='discharge'?'':' ok'):' bad'):'')+(i<earlier.length-1?' old':''));});
    d.append(el('b',String(r.n),'res-n'),el('span',r.title,'res-title'),...prev,
      el('span',resultText(r)+(r.suspect?` · see ${r.suspect} on the photo`:'')+(r.same_as_last===true&&!one?' ✓ same':''),'res-val'));
    if(r.same_as_last===true&&!one&&d.lastChild&&d.lastChild.setAttribute)d.lastChild.setAttribute('title','Same as last time');
    if(r.suspect){d.onclick=()=>{suspectSel=suspectList(S).findIndex(x=>x.letter===r.suspect);zoomOff=false;render(S);};d.className+=' pick';}
    if(one&&r.ok===false)d.appendChild(el('div','STOP. Do not touch the board. Measure check 1 again in 10 minutes.','res-why'));
    else if(one){}
    else if(r.verdict_differs&&r.ok===false)d.appendChild(el('div','Not sure yet: readings differ. Measure this one once more.','res-why amber'));
    else if(r.differs)d.appendChild(el('div','Readings differ: measure this one once more.','res-why amber'));
    else if(!r.suspect&&r.ok===false&&r.words)d.appendChild(el('div','Not OK: '+r.words,'res-why'));
    out.push(d);
  }
  box.replaceChildren(...out);
}
function renderConfirm(s){
  const cap=s.capacitor,box=$('cap-card');box.replaceChildren();
  box.appendChild(el('h3','Check 1, always first: '+(cap.title||'the DC volts left on the board')));
  if(s.attempt>1&&cap.decision!=='CONFIRMED')box.appendChild(el('p',`Attempt ${s.attempt}: look at the two check 1 points again and press Yes. This is asked before every attempt.`,'amber-text'));
  if(cap.none_on_board)box.appendChild(el('p','You said you see no big cylinder capacitor. Check 1 still measures DC volts, across the wall input, and the other checks stay locked until it reads under 5 V.'));
  if(cap.red&&cap.black){box.appendChild(el('p',`Does the RED marker sit on the ${cap.red.label} and the BLACK marker on the ${cap.black.label}?`));
    const row=el('div',null,'row');row.append(btn(cap.decision==='CONFIRMED'?'Yes ✓':'Yes',()=>act({action:'decide',check_id:'discharge',decision:'CONFIRMED'})),btn('Move it',()=>startMove('discharge')),btn('Show',()=>{editing='discharge';render(S);}));box.appendChild(row);}
  else{box.appendChild(el('p',cap.none_on_board?'Tap "Place markers", then tap one wall input point (red) and the other wall input point (black), where the plug wires join the board.':'Tap "Place markers", then tap the + leg (red) and the - leg (black) of the big cylinder capacitor.'));box.appendChild(btn('Place markers',()=>startMove('discharge')));}
  const none=el('label');const cb=el('input');cb.type='checkbox';cb.checked=cap.none_on_board;cb.onchange=()=>act({action:'no_capacitor',value:cb.checked});none.append(cb,' I see no big cylinder capacitor (check 1 then measures across the wall input)');box.appendChild(none);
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
  const ready=s.checks.some(c=>c.decision==='CONFIRMED')&&!s.checks.some(c=>c.decision==='PENDING')&&cap.decision==='CONFIRMED';  // the server enforces the same rule
  $('begin').disabled=!ready;$('begin').textContent=s.attempt>1?`Start attempt ${s.attempt}`:'Start the checks';
}
function startMove(id){editing=id;placing='red';if(id==='manual')manualDraft={red:null,black:null};render(S);}
function renderReading(s){
  const c=s.current;if(!c)return;
  $('step-title').textContent=`Check ${c.n} of ${c.total}: ${c.title}`;$('step-why').textContent=c.why;
  const key=c.id+'|'+c.meter_position+'|'+c.n+'|'+s.attempt;
  if($('dial').dataset.key!==key){$('dial').innerHTML=dialSvg(c.meter_position,c.lcd);$('dial-tile').innerHTML=tileHtml(c.tile,c.n);$('dial').dataset.key=key;}
  $('dial-line').textContent=c.meter_guide.dial;$('dial-warn').textContent=c.meter_guide.warning;$('dial-other').textContent=c.meter_guide.other_meter;
  $('setup-list').replaceChildren(...[c.meter_guide.red_socket,c.meter_guide.black_socket,c.meter_guide.check_meter,c.meter_guide.unit_hint].map(t=>el('li',t)));
  $('probe-where').textContent=`How to do this check:\n1. Turn the knob to the yellow position shown on the meter above.\n2. Plug the leads in as drawn: red in the middle hole, black in the right hole.\n3. Touch the RED probe tip to the ${c.red.label}.\n4. Touch the BLACK probe tip to the ${c.black.label}.\n5. Hold both still for two seconds, read the meter screen, and type the number below.`;
  $('expect').textContent='The meter should show: '+c.expected_words;$('ol-help').textContent=c.meter_guide.screen;
  const unit=$('unit'),stepKey=c.id+'#'+s.attempt;
  if(unit.dataset.for!==stepKey){unit.replaceChildren(...c.units.map(u=>{const o=el('option',UNIT_LABEL[u]);o.value=u;return o;}));unit.dataset.for=stepKey;unit.value=c.unit_fixed.unit||c.units[0];unitTouched=false;$('value').value='';advance();}
  const uf=c.unit_fixed;$('unit-fixed').textContent=uf.label?`${uf.label} ${uf.because}`:uf.because;
  renderQuestion(s,c);
  $('skip').hidden=!c.can_skip;
  $('discharge-wait').hidden=!s.discharge_wait;
  const l=s.last,bn=$('advance-banner');bn.textContent=bannerText(s);bn.hidden=!l;bn.className='banner'+toneClass(l);  // check 1 under 5 V is amber, never a green pass
}
// A new check: unmissable. Banner is already set; bring the top of the step into view, flash the title, focus the number field.
let unitTouched=false;
// A small LCD picture for the "which one is on your screen" question.
function lcdMini(text,align){
  const left=align==='left';
  return `<svg viewBox="0 0 170 64" width="104" height="38" aria-hidden="true"><rect x="2" y="2" width="166" height="60" rx="6" fill="#c9d4b8" stroke="#050607" stroke-width="3"/>`+
    `<text x="${left?14:156}" y="46" text-anchor="${left?'start':'end'}" font-size="40" font-weight="700" font-family="ui-monospace,Consolas,monospace" fill="#22301f" xml:space="preserve">${text}</text></svg>`;
}
function qbutton(html,fn,cls){const b=el('button',null,'qbtn'+(cls?' '+cls:''));b.type='button';b.innerHTML=html;b.onclick=fn;return b;}
function renderQuestion(s,c){
  const q=s.question&&s.question.step_id===c.id?s.question:null,box=$('question');
  $('entry-row').hidden=!!q;box.hidden=!q;if(!q)return;
  const key=q.kind+'|'+q.typed+'|'+c.id;if(box.dataset.key===key)return;box.dataset.key=key;
  const ans=choice=>()=>act({action:'answer',step_id:c.id,question:q.kind,choice}).catch(report);
  const again=btn('Type the number again',()=>act({action:'cancel_question'}).catch(report),'ghost');
  if(q.kind==='lone_one')box.replaceChildren(el('p','You typed 1. Which one is on your meter screen?','q-title'),
    qbutton(lcdMini('1 .','left')+'<span>Only a 1 at the far left, nothing else</span>',ans('ol')),
    qbutton(lcdMini('1.00','right')+'<span>The number 1 with other digits or a decimal, like 1.00 or 001</span>',ans('one')),again);
  else box.replaceChildren(el('p','Did the meter beep?','q-title'),
    qbutton('<b class="beep">)))</b><span>Yes, it beeped</span>',ans('yes'),'inline'),qbutton('<b class="beep">×</b><span>No beep</span>',ans('no'),'inline'),again);
}
let flip=false;
function advance(){
  flip=!flip;$('step-title').className=flip?'flashA':'flashB';
  const bar=$('step-bar');if(bar&&bar.scrollIntoView)bar.scrollIntoView({block:'start',behavior:'smooth'});
  const f=$('value');if(f&&f.focus)f.focus({preventScroll:true});
}
function renderSummary(s){
  const m=s.summary;if(!m)return;$('sum-pointer').textContent=m.pointer||'';$('sum-pointer').hidden=!m.pointer;$('sum-pointer').className='pointer-line'+(m.pointer&&!m.suspects.length?' amber':'');
  $('sum-attempt').textContent=m.attempt_line||'';$('sum-attempt').hidden=!m.attempt_line;$('sum-head').textContent=m.headline;
  $('sum-failed').replaceChildren(...m.failed.map(f=>{const d=el('div',null,'check bad');d.append(el('h3',(f.unsure?'Not sure yet · ':m.failed.length>1&&f.letter?f.letter+' · ':'')+f.part.charAt(0).toUpperCase()+f.part.slice(1)),...(f.unsure?[el('p','The readings changed between attempts: measure this one once more.','amber-text')]:[el('p',f.meaning),el('p',f.repair,'muted')]));return d;}));
  $('sum-advice').textContent=m.advice;$('sum-closing').textContent=m.closing;
  $('sum-passed').textContent=m.passed.length?'Passed: '+m.passed.join('; '):'';$('sum-skipped').textContent=m.skipped.length?'Skipped: '+m.skipped.join('; '):'';
}

// ---- wiring ----
function wire(){
  $('start-over').onclick=()=>{zoomOff=false;suspectSel=0;act({action:'restart'}).catch(report);};
  $('again').onclick=()=>{zoomOff=false;suspectSel=0;act({action:'restart'}).catch(report);};
  $('safety-ok').onclick=()=>act({action:'safety_ack'});
  $('cam-open').onclick=()=>openCamera();$('cam-take').onclick=takeStill;$('cam-use').onclick=()=>useStill().catch(report);$('cam-again').onclick=takeAgain;
  $('cam-select').onchange=()=>openCamera($('cam-select').value);
  $('live-toggle').onclick=()=>toggleLive().catch(report);$('live-video').addEventListener('click',()=>toggleLive().catch(report));
  $('rec-btn').onclick=()=>{if(rec().active())stopRecording().catch(report);else startRecording();};
  if(typeof window!=='undefined'&&window.addEventListener)window.addEventListener('pagehide',leavePage);
  $('take-photo').onchange=e=>sendPhoto(e.target.files[0]).catch(report);
  $('choose-photo').onchange=e=>sendPhoto(e.target.files[0]).catch(report);
  $('demo-photo').onclick=()=>{editing=null;placing=null;act({action:'use_demo_photo'}).catch(report);};
  $('ask-ai').onclick=async()=>{try{if(await act({action:'consent',photo_sha256:S.photo.sha256}))await act({action:'propose'});}catch(e){report(e);}};
  $('manual-start').onclick=()=>startMove('manual');
  $('manual-add').onclick=()=>{if(!manualDraft.red||!manualDraft.black){report(Error('Tap the photo for the red and then the black probe first'));return;}
    act({action:'add_manual',template:$('manual-kind').value,red:{...manualDraft.red,label:$('manual-red').value||'red probe spot'},black:{...manualDraft.black,label:$('manual-black').value||'black probe spot'}}).then(ok=>{if(ok){manualDraft={red:null,black:null};editing=null;placing=null;}}).catch(report);};
  $('begin').onclick=()=>{editing=null;placing=null;act({action:'begin'}).catch(report);};
  $('value').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();$('enter').onclick();}});
  $('unit').onchange=()=>{unitTouched=true;};
  $('enter').onclick=()=>act({action:'reading',step_id:S.current.id,text:$('value').value,unit:unitTouched?$('unit').value:undefined}).catch(report);
  $('ol').onclick=()=>act({action:'reading',step_id:S.current.id,overload:true}).catch(report);
  $('skip').onclick=()=>act({action:'skip',step_id:S.current.id}).catch(report);
  const frame=$('frame');
  $('zoom-toggle').onclick=toggleZoom;
  // One tap on the photo zooms out / in (the button stays as a fallback). Only a real tap: under 8 px and 400 ms, one finger,
  // not while placing a marker, and not on a numbered marker or a suspect letter (those zoom to themselves).
  let down=null,fingers=0;
  frame.addEventListener('pointerdown',e=>{fingers++;down=fingers>1?null:{x:e.clientX,y:e.clientY,t:Date.now(),id:e.pointerId,placing:!!placing};});
  frame.addEventListener('pointercancel',()=>{fingers=Math.max(0,fingers-1);down=null;});
  frame.addEventListener('pointerup',e=>{
    fingers=Math.max(0,fingers-1);const d=down;down=null;
    if(!d||d.placing||placing||e.pointerId!==d.id||!isTap(d,{x:e.clientX,y:e.clientY,t:Date.now()}))return;
    if(e.target&&e.target.closest&&e.target.closest('.marker.ov, .marker.ring'))return;
    toggleZoom();
  });
  frame.addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&canToggleZoom()){e.preventDefault();toggleZoom();}});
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
