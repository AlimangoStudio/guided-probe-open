async page => {
  const checks=[],saved=[],downloads=[],errors=[],network=[];
  const assert=(condition,message)=>{if(!condition)throw Error(message);};
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',request=>{const url=new URL(request.url());network.push({method:request.method(),path:url.pathname,origin:url.origin,protocol:url.protocol});});
  page.on('download',download=>{downloads.push(download);});
  const state=async()=>await (await page.request.get('http://127.0.0.1:8873/state')).json();
  const before=await state();
  assert(before.simulated===true&&String(before.instrument).startsWith('SIMULATOR,NO_HARDWARE'),'Acceptance checks require an isolated --demo server');
  assert(await page.evaluate(()=>window.__cameraFixture.constraints.length===0),'Camera requested at page load');
  await page.locator('#ev-summary').click();
  async function enable(mode='normal') {
    await page.evaluate(mode=>window.__cameraFixture.mode=mode,mode);
    await page.locator('#ev-enable').click();
  }
  async function closed(){await page.waitForFunction(()=>!document.getElementById('ev-video').srcObject);}
  for(const mode of ['denied','unavailable']) {
    await enable(mode);await closed();
    assert(await page.locator('#ev-capture').isDisabled(),'Capture enabled after '+mode);checks.push(mode+' camera refusal');
  }
  await enable('delayed');await page.waitForFunction(()=>!!window.__cameraFixture.pendingPermission);
  await page.locator('#ev-stop').click();await page.evaluate(()=>window.__cameraFixture.pendingPermission());
  await page.waitForFunction(()=>window.__cameraFixture.streams.every(s=>s.getTracks().every(t=>t.readyState==='ended')));
  checks.push('close during permission acquisition');
  await page.evaluate(()=>{window.__cameraFixture.mode='normal';window.__cameraFixture.holdEnumeration=true;});
  await page.locator('#ev-enable').click();await page.waitForFunction(()=>!!window.__cameraFixture.pendingEnumeration);
  await page.locator('#ev-stop').click();await page.evaluate(()=>window.__cameraFixture.pendingEnumeration());await closed();
  assert(!/Live camera/i.test(await page.locator('#ev-status').textContent()),'Late enumeration restored stale status');
  checks.push('close during enumeration');
  await page.locator('#ev-camera').selectOption('SIM_HDMI');await enable();
  await page.waitForFunction(()=>!document.getElementById('ev-capture').disabled);
  assert(await page.evaluate(()=>window.__cameraFixture.constraints.at(-1).video.deviceId.exact==='SIM_HDMI'),'Wrong selected camera');
  checks.push('selected synthetic HDMI source; real MediaStream preview');
  await page.setViewportSize({width:1440,height:1000});
  await page.evaluate(()=>window.scrollTo(0,0));
  await page.screenshot({path:'output/playwright/pr3/desktop.png',fullPage:true});
  const widths=[];
  for(const width of [1440,375,320]) {
    await page.setViewportSize({width,height:900});
    const size=await page.evaluate(()=>({viewport:innerWidth,scroll:document.documentElement.scrollWidth}));
    assert(size.viewport===size.scroll,'Horizontal overflow at '+width);widths.push(size);
  }
  await page.screenshot({path:'output/playwright/pr3/mobile.png',fullPage:true});
  async function capturePair() {
    const count=downloads.length,first=await page.evaluate(()=>window.__cameraFixture.exports.length);
    await page.locator('#ev-capture').click();
    await page.waitForFunction(n=>window.__cameraFixture.exports.length>=n+2,first);
    await page.waitForFunction(()=>!document.getElementById('ev-capture').disabled);
    for(let i=0;i<100&&downloads.length<count+2;i++)await page.waitForTimeout(20);
    assert(downloads.length===count+2,'Expected both browser downloads');
    const pair=downloads.slice(count),names=[];
    for(const download of pair){const name=download.suggestedFilename();assert(/^guided-probe-[a-f0-9-]+\.png(?:\.json)?$/.test(name),'Unsafe download name');await download.saveAs('output/playwright/pr3/'+name);saved.push(name);names.push(name);}
    const manifest=await page.evaluate(async i=>JSON.parse(await window.__cameraFixture.exports[i+1].blob.text()),first);
    assert(manifest.probe_points_verified===false&&manifest.diagnostic_authority===false,'Capture promoted diagnostic authority');
    return {manifest,names};
  }
  const first=await capturePair(),second=await capturePair();
  assert(first.manifest.capture_id!==second.manifest.capture_id,'Capture filenames collide');
  assert(first.manifest.state.simulated===true,'Simulation provenance missing');
  checks.push('repeated real PNG downloads plus asynchronous JSON manifests');
  await page.evaluate(()=>window.__cameraFixture.stateMode='timeout');
  const timeout=await capturePair();assert(timeout.manifest.state===null&&timeout.manifest.error,'Missing state not explicit');
  checks.push('state timeout still exports explicit uncorrelated image');
  const n=downloads.length;
  await page.locator('#ev-capture').click();await page.waitForFunction(()=>window.__cameraFixture.pendingState>0);
  await page.locator('#ev-stop').click();await closed();
  await page.waitForFunction(()=>document.getElementById('ev-capture').disabled);
  await page.waitForTimeout(200);assert(downloads.length===n,'Close exported a cancelled still');
  checks.push('close cancels in-flight state/capture');
  await page.evaluate(()=>window.__cameraFixture.stateMode='normal');await enable();
  await page.waitForFunction(()=>!document.getElementById('ev-record').disabled);
  const videoStart=await page.evaluate(()=>window.__cameraFixture.exports.length),downloadStart=downloads.length;
  await page.locator('#ev-record').click();await page.waitForTimeout(1300);await page.locator('#ev-record-stop').click();
  await page.waitForFunction(n=>window.__cameraFixture.exports.length>=n+2,videoStart);
  for(let i=0;i<100&&downloads.length<downloadStart+2;i++)await page.waitForTimeout(20);
  for(const download of downloads.slice(downloadStart)){const name=download.suggestedFilename();await download.saveAs('output/playwright/pr3/'+name);saved.push(name);}
  const video=await page.evaluate(async i=>{
    const [data,meta]=window.__cameraFixture.exports.slice(i,i+2),m=JSON.parse(await meta.blob.text());
    const v=document.createElement('video'),url=URL.createObjectURL(data.blob);v.muted=true;v.src=url;
    const result=await new Promise((resolve,reject)=>{v.onloadeddata=()=>resolve({width:v.videoWidth,height:v.videoHeight});v.onerror=()=>reject(Error('Recorded video cannot decode'));});
    v.src='';URL.revokeObjectURL(url);return {manifest:m,decoded:result};
  },videoStart);
  assert(video.decoded.width===640&&video.decoded.height===360,'Unexpected decoded clip dimensions');
  assert(video.manifest.synchronized_sampling===false&&video.manifest.audio_requested===false,'Video overstates evidence');
  checks.push('real MediaRecorder video decodes with hash-linked start/end sidecar');
  await page.evaluate(()=>{const f=window.__cameraFixture;f.streams.at(-1).getVideoTracks()[0].dispatchEvent(new Event('ended'));});
  await closed();checks.push('synthetic device disconnect cleans up stream');
  const after=await state();
  assert(before.status===after.status&&before.controls.revision===after.controls.revision&&after.history.length===0,'Camera changed instrument state');
  assert(network.every(r=>['blob:','data:'].includes(r.protocol)||(r.origin==='http://127.0.0.1:8873'&&r.method==='GET'&&['/state','/overlay.svg','/favicon.ico'].includes(r.path))),'Unexpected camera network action: '+JSON.stringify(network));
  checks.push('camera operations issue no instrument POST or external request');
  await page.locator('#import-photo').setInputFiles('output/playwright/pr3/'+first.manifest.image_file);
  await page.waitForFunction(()=>document.getElementById('start').disabled);
  let imported;
  for(let i=0;i<100;i++){imported=await state();if(imported.photo_review)break;await page.waitForTimeout(30);}
  assert(!!imported.photo_review&&imported.photo_sha256===first.manifest.image_sha256,'Imported original does not match captured PNG');
  const overlay=await (await page.request.get('http://127.0.0.1:8873/overlay.svg')).text();
  assert(!overlay.includes('>RED<')&&!overlay.includes('>BLACK<'),'Unverified capture gained probe markers');
  checks.push('exact captured PNG re-import preserves SHA-256 without probe markers');
  assert(errors.length===0,'Application browser errors: '+errors.join('; '));
  assert(await page.evaluate(()=>window.__cameraFixture.constraints.every(c=>c.audio===false)),'Microphone was requested');
  await page.evaluate(report=>window.__pr3Report=report,{status:'PASS_SYNTHETIC_BROWSER_ONLY',checks,viewports:widths,saved_files:saved,
    first_capture_hash:first.manifest.image_sha256,video_sha256:video.manifest.video_sha256,
    device_constraints_audio_false:true,physical_camera_opened:false,camera_commissioned:false,
    synchronized_sampling:false,diagnostic_authority:false,errors});
}
