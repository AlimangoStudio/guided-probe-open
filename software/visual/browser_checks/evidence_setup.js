async page => {
  await page.addInitScript(() => {
    const f=window.__cameraFixture={mode:'normal',holdEnumeration:false,constraints:[],streams:[],exports:[],pendingPermission:null,pendingEnumeration:null,stateMode:'normal',pendingState:0};
    const nativeCreate=URL.createObjectURL.bind(URL),nativeRevoke=URL.revokeObjectURL.bind(URL),blobs=new Map();
    URL.createObjectURL=blob=>{const url=nativeCreate(blob);blobs.set(url,blob);return url;};
    URL.revokeObjectURL=url=>{blobs.delete(url);return nativeRevoke(url);};
    const click=HTMLAnchorElement.prototype.click;
    HTMLAnchorElement.prototype.click=function(){if(this.download&&blobs.has(this.href))f.exports.push({name:this.download,blob:blobs.get(this.href)});return click.call(this);};
    const list=[{kind:'videoinput',deviceId:'SIM_MICROSCOPE',label:'Synthetic USB microscope'},{kind:'videoinput',deviceId:'SIM_HDMI',label:'Synthetic HDMI capture'}];
    function makeStream(){
      const canvas=document.createElement('canvas');canvas.width=640;canvas.height=360;
      const ctx=canvas.getContext('2d');let frame=0;
      const draw=()=>{ctx.fillStyle='#173848';ctx.fillRect(0,0,640,360);ctx.fillStyle='#ffcf62';ctx.font='26px sans-serif';ctx.fillText('SYNTHETIC MEDIA / NO CAMERA',28,90);ctx.fillText('Fixture frame '+ ++frame,28,150);};
      draw();const stream=canvas.captureStream(10),timer=setInterval(draw,100);
      for(const track of stream.getTracks()){const stop=track.stop.bind(track);track.stop=()=>{clearInterval(timer);stop();};}
      f.streams.push(stream);return stream;
    }
    Object.defineProperty(navigator.mediaDevices,'enumerateDevices',{value:()=>f.holdEnumeration?new Promise(resolve=>f.pendingEnumeration=()=>{f.holdEnumeration=false;resolve(list);}):Promise.resolve(list)});
    Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:constraints=>{
      f.constraints.push(constraints);
      if(f.mode==='denied')return Promise.reject(new DOMException('Synthetic permission denied','NotAllowedError'));
      if(f.mode==='unavailable')return Promise.reject(new DOMException('Synthetic camera unavailable','NotFoundError'));
      if(f.mode==='delayed')return new Promise(resolve=>f.pendingPermission=()=>resolve(makeStream()));
      return Promise.resolve(makeStream());
    }});
    const fetch=window.fetch.bind(window);
    window.fetch=(url,options)=>{
      if(url==='/state'&&options?.signal&&f.stateMode==='timeout'){
        f.pendingState++;
        return new Promise((_,reject)=>{const abort=()=>{f.pendingState--;reject(new DOMException('Synthetic state timeout','AbortError'));};
          if(options.signal.aborted)abort();else options.signal.addEventListener('abort',abort,{once:true});});
      }
      return fetch(url,options);
    };
  });
  await page.reload();
  await page.locator('#ev-summary').waitFor();
}
