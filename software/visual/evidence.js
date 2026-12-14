/* Local opt-in camera evidence. No instrument actions or inferred probe positions. */
(() => {
  const $=id=>document.getElementById(id), panel=document.createElement('section');
  panel.className='card';
  panel.innerHTML='<details id="ev-panel"><summary id="ev-summary">Camera evidence · CLOSED</summary><p>Local USB microscope, webcam or HDMI capture. Live video is not a verified probe map. No microphone or upload.</p><label>Camera<select id="ev-camera"></select></label><div class="row"><button id="ev-enable">Enable camera</button><button id="ev-stop" disabled>Close camera</button></div><video id="ev-video" hidden autoplay muted playsinline style="width:100%;max-height:55vh;background:#071117"></video><div class="row"><button id="ev-capture" disabled>Capture evidence</button><button id="ev-record" disabled>Record video</button><button id="ev-record-stop" disabled>Stop recording</button></div><p id="ev-status" role="status">Camera closed. Nothing is uploaded.</p><small>Exports request two local downloads; verify both files were saved. Close cancels unfinished exports. Recording is limited to 60 seconds / 64 MiB, with asynchronous start/end context only.</small></details>';
  $('photo').insertAdjacentElement('beforebegin',panel);
  const LIMIT={pixels:3840*2160,dimension:4096,still:20*1024*1024,clip:64*1024*1024,clipMs:60000,urls:8};
  const pendingURLs=new Map(),requests=new Set();
  let stream=null,opening=false,generation=0,captureJob=null,recordJob=null;
  const status=message=>$('ev-status').textContent=message;
  const live=ticket=>ticket===generation&&!!stream;
  const ready=()=>!!stream&&$('ev-video').srcObject===stream&&$('ev-video').videoWidth>0&&$('ev-video').readyState>=2;
  const room=()=>pendingURLs.size+2<=LIMIT.urls;
  function buttons() {
    const busy=!!captureJob||!!recordJob;
    $('ev-enable').disabled=opening||!!stream||!navigator.mediaDevices?.getUserMedia;
    $('ev-stop').disabled=!opening&&!stream;
    $('ev-camera').disabled=opening||!!stream;
    $('ev-capture').disabled=opening||!ready()||busy||!room();
    $('ev-record').disabled=opening||!ready()||busy||!room()||typeof window.MediaRecorder!=='function';
    $('ev-record-stop').disabled=!recordJob||!!recordJob.finishing||!!recordJob.stopRequested;
    $('ev-video').hidden=!stream;
    $('ev-summary').textContent='Camera evidence · '+(recordJob&&!recordJob.cancelled?'RECORDING / FINALIZING':stream?'LIVE':opening?'OPENING':'CLOSED');
  }
  async function bounded(promise,ms,message) {
    let timer;
    try {return await Promise.race([promise,new Promise((_,reject)=>timer=setTimeout(()=>reject(Error(message)),ms))]);}
    finally {clearTimeout(timer);}
  }
  function downloadPair(blob,name,manifest) {
    if(!room())throw Error('Wait for the previous export requests to finish.');
    for(const [data,file] of [[blob,name],[new Blob([JSON.stringify(manifest,null,2)],{type:'application/json'}),name+'.json']]) {
      const url=URL.createObjectURL(data),a=document.createElement('a');
      pendingURLs.set(url,null);a.href=url;a.download=file;a.hidden=true;
      pendingURLs.set(url,setTimeout(()=>{URL.revokeObjectURL(url);pendingURLs.delete(url);buttons();},5000));
      document.body.appendChild(a);try{a.click();}finally{a.remove();}
    }
  }
  async function devices(ticket=generation) {
    if(!navigator.mediaDevices?.enumerateDevices)throw Error('Camera API unavailable in this browser/context.');
    const list=(await bounded(navigator.mediaDevices.enumerateDevices(),2000,'Camera list timed out.')).filter(d=>d.kind==='videoinput');
    if(ticket!==generation)return;
    const select=$('ev-camera'),old=select.value;
    select.replaceChildren(new Option('Default camera',''),...list.map((d,i)=>new Option(d.label||'Camera '+(i+1),d.deviceId)));
    if(list.some(d=>d.deviceId===old))select.value=old;
  }
  function stopRecording(job) {
    if(!job||job.finishing||job.stopRequested)return;
    job.stopRequested=true;clearTimeout(job.timer);buttons();
    if(job.recorder.state!=='inactive') {try{job.recorder.stop();}catch(e){job.error=e.message;finishRecording(job);}}
    else if(job.error)finishRecording(job);
  }
  function close(message='Camera closed. Unfinished exports cancelled.') {
    generation++;opening=false;
    if(captureJob)captureJob.cancelled=true;
    if(recordJob){
      const closing=recordJob;closing.cancelled=true;stopRecording(closing);closing.chunks.length=0;
      if(!closing.finishing&&recordJob===closing)recordJob=null;
    }
    for(const controller of requests)controller.abort();
    if(stream)stream.getTracks().forEach(track=>track.stop());
    stream=null;$('ev-video').srcObject=null;buttons();status(message);
  }
  $('ev-enable').onclick=async()=>{
    if(opening||stream)return;
    const ticket=++generation;opening=true;buttons();
    try {
      const id=$('ev-camera').value;
      const acquired=await navigator.mediaDevices.getUserMedia({audio:false,video:{...(id?{deviceId:{exact:id}}:{}),width:{ideal:3840},height:{ideal:2160}}});
      if(ticket!==generation){acquired.getTracks().forEach(track=>track.stop());return;}
      acquired.getAudioTracks().forEach(track=>track.stop());
      const videoTracks=acquired.getVideoTracks();
      if(!videoTracks.length){acquired.getTracks().forEach(track=>track.stop());throw Error('No video track returned.');}
      const active=new MediaStream(videoTracks);stream=active;
      videoTracks.forEach(track=>track.addEventListener('ended',()=>{if(stream===active)close('Camera disconnected. Unfinished exports cancelled.');}));
      $('ev-video').srcObject=active;buttons();
      let warning='';try{await devices(ticket);}catch(e){warning=' Device list unavailable.';}
      if(live(ticket))status('Live camera. Verify probe points only on an imported frozen still.'+warning);
    }catch(e){if(ticket===generation)close(e.message);}
    finally {if(ticket===generation){opening=false;buttons();}}
  };
  $('ev-stop').onclick=()=>close();
  for(const name of ['loadedmetadata','loadeddata','canplay','resize'])$('ev-video').addEventListener(name,buttons);
  async function evidenceState() {
    const controller=new AbortController();requests.add(controller);
    const requested_at=new Date().toISOString(),start=performance.now();
    const timer=setTimeout(()=>controller.abort(),2000);
    try {
      const r=await fetch('/state',{cache:'no-store',signal:controller.signal});
      if(!r.ok)throw Error('State unavailable.');
      const s=await r.json();
      return {requested_at,received_at:new Date().toISOString(),browser_request_interval_ms:[start,performance.now()],
        simulated:s.simulated,step:s.step,photo_sha256:s.photo_sha256,sequence_revision:s.sequence?.revision,
        control_revision:s.controls?.revision,power_state:s.power_state,
        measurement:{value:s.value,unit:s.unit,status:s.status,mode:s.mode,instrument:s.instrument},power_telemetry:s.power_telemetry??null};
    } finally {clearTimeout(timer);requests.delete(controller);}
  }
  const context=async()=>{try{return {state:await evidenceState(),error:null};}catch(e){return {state:null,error:e.message};}};
  const digest=async blob=>Array.from(new Uint8Array(await bounded(crypto.subtle.digest('SHA-256',await blob.arrayBuffer()),5000,'Hashing timed out.')),b=>b.toString(16).padStart(2,'0')).join('');
  const identity=()=>({id:crypto.randomUUID(),utc:new Date().toISOString(),clock:performance.now()});
  $('ev-capture').onclick=async()=>{
    if(captureJob||recordJob)return;
    const ticket=generation,job={ticket,cancelled:false};let canvas;
    try {
      if(!ready())throw Error('Camera not ready.');
      if(!room())throw Error('Wait for previous export requests.');
      const video=$('ev-video'),w=video.videoWidth,h=video.videoHeight;
      if(!Number.isInteger(w)||!Number.isInteger(h)||w>LIMIT.dimension||h>LIMIT.dimension||w*h>LIMIT.pixels)throw Error('Frame exceeds the 4K capture budget.');
      captureJob=job;buttons();
      canvas=document.createElement('canvas');canvas.width=w;canvas.height=h;
      const stamp=identity();canvas.getContext('2d').drawImage(video,0,0);const drawn=performance.now();
      const png=await bounded(new Promise(resolve=>canvas.toBlob(resolve,'image/png')),5000,'Image encoding timed out.');
      if(job.cancelled||!live(ticket))return;
      if(!png||!png.size||png.size>LIMIT.still)throw Error('PNG is empty or exceeds the 20 MiB import limit.');
      const hash=await digest(png);if(job.cancelled||!live(ticket))return;
      const result=await context();if(job.cancelled||!live(ticket))return;
      const name='guided-probe-'+stamp.id+'.png';
      const manifest={version:2,kind:'camera-still',capture_id:stamp.id,captured_at:stamp.utc,
        browser_draw_interval_ms:[stamp.clock,drawn],camera_exposure_time_known:false,
        image_sha256:hash,image_file:name,width:w,height:h,...result,
        correlation:'UNVERIFIED_ASYNCHRONOUS_CONTEXT',probe_points_verified:false,diagnostic_authority:false};
      downloadPair(png,name,manifest);status('PNG and context downloads requested. Check both files were saved; import the exact PNG separately for probe review.');
    }catch(e){if(ticket===generation&&!job.cancelled)status(e.message);}
    finally {if(canvas){canvas.width=0;canvas.height=0;}if(captureJob===job)captureJob=null;buttons();}
  };
  async function finishRecording(job) {
    if(job.finishing)return;job.finishing=true;clearTimeout(job.timer);buttons();
    try {
      if(job.cancelled||!live(job.ticket))return;
      if(job.overflow)throw Error('Recording exceeded 64 MiB; incomplete clip discarded.');
      if(job.error)throw Error('Recording failed; clip discarded: '+job.error);
      if(!job.chunks.length)throw Error('No video data; clip not exported.');
      const ended=identity(),endContext=context();
      const type=job.recorder.mimeType||'video/webm',blob=new Blob(job.chunks,{type});
      if(blob.size>LIMIT.clip)throw Error('Recording exceeds byte limit.');
      const hash=await digest(blob),[start,end]=await Promise.all([job.startContext,endContext]);
      if(job.cancelled||!live(job.ticket))return;
      const name='guided-probe-'+job.stamp.id+(type.includes('mp4')?'.mp4':'.webm');
      downloadPair(blob,name,{version:2,kind:'camera-video',recording_id:job.stamp.id,video_file:name,
        video_sha256:hash,bytes:blob.size,mime_type:type,audio_requested:false,
        started_at:job.stamp.utc,ended_at:ended.utc,browser_recording_interval_ms:[job.stamp.clock,ended.clock],
        start_context:start,end_context:end,stop_reason:job.reason,
        correlation:'UNVERIFIED_ASYNCHRONOUS_CONTEXT',synchronized_sampling:false,diagnostic_authority:false});
      status('Video and context downloads requested. Verify both files. Synchronized instrument sampling is not established.');
    }catch(e){if(job.ticket===generation&&!job.cancelled)status(e.message);}
    finally {job.chunks.length=0;if(recordJob===job)recordJob=null;buttons();}
  }
  $('ev-record').onclick=()=>{
    if(!ready()||captureJob||recordJob||!room())return;
    let job;
    try {
      const active=new MediaRecorder(stream,{videoBitsPerSecond:4000000});
      job={ticket:generation,recorder:active,chunks:[],bytes:0,stamp:identity(),reason:'RECORDER_STOP',cancelled:false};
      recordJob=job;
      active.ondataavailable=e=>{
        if(job.finishing||job.cancelled||!e.data.size)return;
        job.bytes+=e.data.size;
        if(job.bytes>LIMIT.clip){job.overflow=true;job.reason='BYTE_LIMIT';stopRecording(job);}
        else job.chunks.push(e.data);
      };
      active.onstop=()=>finishRecording(job);
      active.onerror=e=>{job.error=e.error?.message||'MediaRecorder error';stopRecording(job);};
      active.start(1000);job.startContext=context();
      job.timer=setTimeout(()=>{job.reason='TIME_LIMIT';stopRecording(job);},LIMIT.clipMs);
      buttons();status('Recording local video, at most 60 seconds / 64 MiB. No microphone.');
    }catch(e){if(job)clearTimeout(job.timer);recordJob=null;buttons();status(e.message);}
  };
  $('ev-record-stop').onclick=()=>{if(recordJob&&!recordJob.stopRequested)recordJob.reason='USER_STOP';stopRecording(recordJob);};
  window.addEventListener('pagehide',()=>{close();for(const [url,timer] of pendingURLs){clearTimeout(timer);URL.revokeObjectURL(url);}pendingURLs.clear();});
  navigator.mediaDevices?.addEventListener?.('devicechange',()=>devices().catch(()=>{}));
  devices().catch(e=>status(e.message));buttons();
})();
