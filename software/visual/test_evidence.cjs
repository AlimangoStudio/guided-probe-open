/* Deterministic lifecycle regressions. Synthetic streams; no browser/device opens. */
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const {webcrypto}=require('node:crypto');
const source=fs.readFileSync(__dirname+'/evidence.js','utf8');
const tick=()=>new Promise(setImmediate);
const deferred=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};};
function harness(options={}) {
  const nodes=new Map(),downloads=[],urls=new Map(),timers=new Map(),recorders=[],tracks=[],controllers=[];
  let serial=0,enumerations=0,getCalls=0;
  const node=id=>{if(!nodes.has(id))nodes.set(id,{id,disabled:false,value:'',textContent:'',videoWidth:320,videoHeight:240,
    currentTime:1,readyState:2,srcObject:null,open:false,style:{},append(){},appendChild(){},remove(){},
    insertAdjacentElement(){},setAttribute(){},addEventListener(){},classList:{toggle(){},add(){},remove(){}},
    replaceChildren(...children){this.children=children;this.value=children[0]?.value||'';}});return nodes.get(id);};
  class Track {constructor(kind='video'){this.kind=kind;this.readyState='live';this.listeners={};tracks.push(this);}
    stop(){this.readyState='ended';}addEventListener(e,fn){this.listeners[e]=fn;}getSettings(){return {width:320,height:240};}}
  class Stream {constructor(t=[new Track()]){this.tracks=t;}getTracks(){return this.tracks;}getVideoTracks(){return this.tracks.filter(t=>t.kind==='video');}getAudioTracks(){return this.tracks.filter(t=>t.kind==='audio');}}
  class Recorder {static isTypeSupported(){return true;}constructor(s){this.stream=s;this.state='inactive';this.mimeType='video/webm';recorders.push(this);}
    start(){if(options.startThrows)throw Error('Recorder start failed');this.state='recording';}
    stop(){this.state='inactive';if(options.deferStopEvent)return;queueMicrotask(()=>{if(options.finalChunk)this.ondataavailable?.({data:new Blob(['final'])});this.onstop?.();});}
    chunk(data){this.ondataavailable?.({data});}}
  const document={head:{append(){}},body:{append(){},appendChild(){}},getElementById:node,
    createElement(tag){const e=node('created-'+(++serial));
      if(tag==='section')Object.defineProperty(e,'innerHTML',{set(text){for(const m of text.matchAll(/id="([^"]+)"/g))node(m[1]);}});
      if(tag==='canvas'){e.getContext=()=>({drawImage(){}});e.toBlob=cb=>options.blobGate?options.blobGate.promise.then(cb):queueMicrotask(()=>cb(new Blob(['synthetic PNG'],{type:'image/png'})));}
      if(tag==='a')e.click=()=>downloads.push({name:e.download,blob:urls.get(e.href)});
      return e;}};
  const mediaDevices={enumerateDevices(){enumerations++;if(options.enumGate&&enumerations===2)return options.enumGate.promise;
      return Promise.resolve([{kind:'videoinput',deviceId:'SIM_CAMERA',label:'Synthetic camera'}]);},
    getUserMedia(){getCalls++;if(options.denied)return Promise.reject(Error('Permission denied'));
      if(options.openGate)return options.openGate.promise;return Promise.resolve(options.withAudio?new Stream([new Track(),new Track('audio')]):new Stream());},addEventListener(){}};
  const fetch=async(_path,init={})=>{if(options.stateFailure)throw Error('State unavailable');return {ok:true,json:async()=>({simulated:true,step:'SIM_TEST',photo_sha256:'fixture',sequence:{revision:0},controls:{revision:0}})};};
  const context={document,navigator:{mediaDevices},Blob,MediaStream:Stream,MediaRecorder:Recorder,
    crypto:webcrypto,Uint8Array,Date,performance,AbortSignal,AbortController,console,Option:function(text,value){this.text=text;this.value=value;},
    fetch,URL:{createObjectURL(blob){const id='blob:'+ ++serial;urls.set(id,blob);return id;},revokeObjectURL(id){urls.delete(id);}},
    setTimeout(fn,ms){const id=++serial;timers.set(id,{fn,ms});return id;},clearTimeout(id){timers.delete(id);}};
  context.window=context;context.addEventListener=(name,fn)=>{};
  vm.runInNewContext(source,context);
  return {node,downloads,recorders,tracks,timers,Stream,Track,getCalls:()=>getCalls,
    async open(){await node('ev-enable').onclick();await tick();},async flush(){for(let i=0;i<12;i++)await tick();}};
}
const cases=[];const test=(name,fn)=>cases.push([name,fn]);
test('no camera permission request occurs at load',async()=>{const h=harness();await h.flush();assert.equal(h.getCalls(),0);});
test('denied permission leaves camera closed',async()=>{const h=harness({denied:true});await h.open();assert.equal(h.node('ev-video').srcObject,null);assert.match(h.node('ev-status').textContent,/denied/i);});
test('close during permission request stops the late stream',async()=>{const gate=deferred(),h=harness({openGate:gate});const pending=h.node('ev-enable').onclick();h.node('ev-stop').onclick();const stream=new h.Stream();gate.resolve(stream);await pending;assert.ok(stream.getTracks().every(t=>t.readyState==='ended'));assert.equal(h.node('ev-video').srcObject,null);});
test('late enumeration cannot relabel a closed camera live',async()=>{const gate=deferred(),h=harness({enumGate:gate});await h.flush();const pending=h.node('ev-enable').onclick();await tick();h.node('ev-stop').onclick();gate.resolve([]);await pending;assert.doesNotMatch(h.node('ev-status').textContent,/Live camera/i);});
test('closing while a still encodes cancels its exports',async()=>{const gate=deferred(),h=harness({blobGate:gate});await h.open();const pending=h.node('ev-capture').onclick();h.node('ev-stop').onclick();gate.resolve(new Blob(['PNG']));await pending;assert.equal(h.downloads.length,0);});
test('oversized recording never exports a misleading partial clip',async()=>{const h=harness();await h.open();h.node('ev-record').onclick();const rec=h.recorders[0];rec.chunk(new Blob(['partial']));rec.chunk({size:65*1024*1024});await h.flush();assert.equal(h.downloads.length,0);});
test('capture before first frame exports nothing',async()=>{const h=harness();await h.open();h.node('ev-video').videoWidth=0;await h.node('ev-capture').onclick();assert.equal(h.downloads.length,0);});
test('a still hash matches exported bytes and has no diagnostic authority',async()=>{const h=harness();await h.open();await h.node('ev-capture').onclick();assert.equal(h.downloads.length,2);const [png,json]=h.downloads,m=JSON.parse(await json.blob.text());assert.equal(m.image_file,png.name);assert.equal(m.image_sha256,require('node:crypto').createHash('sha256').update(Buffer.from(await png.blob.arrayBuffer())).digest('hex'));assert.equal(m.diagnostic_authority,false);assert.equal(m.probe_points_verified,false);assert.equal(m.state.simulated,true);});
test('repeated clicks cannot create overlapping capture exports',async()=>{const gate=deferred(),h=harness({blobGate:gate});await h.open();const first=h.node('ev-capture').onclick();await h.node('ev-capture').onclick();gate.resolve(new Blob(['PNG']));await first;assert.equal(h.downloads.length,2);});
test('state failure is explicit and does not erase a valid still',async()=>{const h=harness({stateFailure:true});await h.open();await h.node('ev-capture').onclick();const m=JSON.parse(await h.downloads[1].blob.text());assert.equal(m.state,null);assert.match(m.error,/unavailable/);});
test('oversized frame and oversized encoded still are refused',async()=>{let h=harness();await h.open();h.node('ev-video').videoWidth=9000;await h.node('ev-capture').onclick();assert.equal(h.downloads.length,0);const gate=deferred();h=harness({blobGate:gate});await h.open();const p=h.node('ev-capture').onclick();gate.resolve({size:21*1024*1024});await p;assert.equal(h.downloads.length,0);});
test('double Stop waits for the final recorder data event',async()=>{const h=harness({finalChunk:true});await h.open();h.node('ev-record').onclick();h.recorders[0].chunk(new Blob(['initial']));h.node('ev-record-stop').onclick();h.node('ev-record-stop').onclick();await h.flush();assert.equal(await h.downloads[0].blob.text(),'initialfinal');});
test('recording timeout exports a complete clip and asynchronous sidecar',async()=>{const h=harness();await h.open();h.node('ev-record').onclick();h.recorders[0].chunk(new Blob(['video']));[...h.timers.values()].find(t=>t.ms===60000).fn();await h.flush();assert.equal(h.downloads.length,2);const m=JSON.parse(await h.downloads[1].blob.text());assert.equal(m.stop_reason,'TIME_LIMIT');assert.equal(m.synchronized_sampling,false);assert.equal(m.audio_requested,false);assert.equal(m.video_sha256,require('node:crypto').createHash('sha256').update('video').digest('hex'));});
test('closing cancels recording and cleans up unexpected audio tracks',async()=>{const h=harness({withAudio:true});await h.open();h.node('ev-record').onclick();assert.ok(h.recorders[0].stream.getTracks().every(t=>t.kind==='video'));assert.ok(h.tracks.filter(t=>t.kind==='audio').every(t=>t.readyState==='ended'));h.recorders[0].chunk(new Blob(['discard']));h.node('ev-stop').onclick();await h.flush();assert.equal(h.downloads.length,0);assert.ok(h.tracks.every(t=>t.readyState==='ended'));});
test('recorder startup failure leaves no recording timer or stuck controls',async()=>{const h=harness({startThrows:true});await h.open();h.node('ev-record').onclick();assert.equal([...h.timers.values()].filter(t=>t.ms===60000).length,0);assert.equal(h.node('ev-record').disabled,false);});
test('an unsolicited recorder stop is not attributed to the user',async()=>{const h=harness();await h.open();h.node('ev-record').onclick();h.recorders[0].chunk(new Blob(['video']));h.recorders[0].stop();await h.flush();assert.equal(JSON.parse(await h.downloads[1].blob.text()).stop_reason,'RECORDER_STOP');});
test('late stop event cannot block or clear a reopened recording',async()=>{const h=harness({deferStopEvent:true});await h.open();h.node('ev-record').onclick();const old=h.recorders[0];h.node('ev-stop').onclick();await h.open();h.node('ev-record').onclick();assert.equal(h.recorders.length,2);old.onstop();await h.flush();assert.equal(h.node('ev-record-stop').disabled,false);assert.equal(h.downloads.length,0);h.node('ev-stop').onclick();});
(async()=>{let failed=0;for(const [name,fn] of cases){try{await fn();console.log('PASS '+name);}catch(e){failed++;console.error('FAIL '+name+': '+e.message);}}if(failed)process.exitCode=1;console.log(`${cases.length-failed}/${cases.length} evidence regressions passed`);})();
