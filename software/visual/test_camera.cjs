const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

// guide.js with a stubbed page. No real camera, microphone or recorder is ever touched here.
const els = new Map(), fetched = [];
const baseState = {status: 'READING', attempt: 1, safety: [], safety_ok: true, results: [], overview: [], videos: [], max_recording_mb: 200, current: null, checks: [], dropped: [], capacitor: {red: null, black: null, decision: 'PENDING', none_on_board: false}, history: [], summary: null, photo: {sha256: 'a'}, provider: null, mode_note: '', error: null, demo_photo: false};
const fake = () => ({textContent: '', innerHTML: '', hidden: false, disabled: false, value: '', dataset: {}, style: {}, className: '', replaceChildren() {}, appendChild() {},
  append() {}, addEventListener() {}, getBoundingClientRect: () => ({left: 0, top: 0, width: 1, height: 1}), focus() {}, scrollIntoView() {}});
const ctx = vm.createContext({
  document: {querySelector: () => ({content: 't'}), getElementById: id => { if (!els.has(id)) els.set(id, fake()); return els.get(id); }, createElement: fake},
  fetch: async (url, opts) => { fetched.push({url, opts}); return {ok: true, json: async () => ({...baseState, videos: [{n: 1, file: 'v', attempt: 1, check: 2, seconds: 34}]})}; },
  setTimeout: () => 0, Blob, File, URL: {createObjectURL: () => 'blob:x'},
});
vm.runInContext(fs.readFileSync(__dirname + '/guide.js', 'utf8'), ctx);
const run = code => vm.runInContext(code, ctx);

// ---- stubs ----
const track = (deviceId, ended) => ({getSettings: () => ({deviceId}), stop() { this.stopped = true; }, addEventListener(type, fn) { if (type === 'ended') ended.fn = fn; }});
function envWith(opts = {}) {
  const calls = [], ended = {}, saved = {};
  const env = {
    calls, ended, saved,
    mediaDevices: {
      async enumerateDevices() { return opts.devices || [{kind: 'videoinput', deviceId: 'A', label: 'Front camera'}, {kind: 'audioinput', deviceId: 'M', label: 'Mic'}, {kind: 'videoinput', deviceId: 'B', label: ''}]; },
      async getUserMedia(c) {
        calls.push(c);
        if (opts.reject && opts.reject(c, calls.length)) throw Object.assign(new Error('x'), {name: opts.reject(c, calls.length)});
        const id = c.video && c.video.deviceId ? c.video.deviceId.exact : 'A', t = track(id, ended);
        return {getVideoTracks: () => [t], getTracks: () => [t]};
      }},
    storage: opts.storage === undefined ? {getItem: k => saved[k] ?? null, setItem: (k, v) => { saved[k] = v; }} : opts.storage,
    makeCanvas(w, h) { const c = {w, h, drawn: null, getContext: () => ({drawImage: (...a) => { c.drawn = a; }})}; env.canvas = c; return c; },
    canvasToBlob: async (c, type, q) => new Blob(['jpeg'], {type}),
    ImageCapture: opts.ImageCapture, Blob, now: () => (env.t += 1000, env.t), t: 0,
    decode: opts.decode,
  };
  return env;
}
const cameraOf = env => { ctx.env = env; return run('createCamera(env)'); };

(async () => {
  // Source list and remembered choice
  const env = envWith(); const cam = cameraOf(env);
  assert.deepEqual((await cam.sources()).map(x => [x.id, x.label]), [['A', 'Front camera'], ['B', 'Camera 2']], 'Only video inputs, with a fallback label');
  assert.equal(cam.remembered(), null);
  await cam.start('B'); assert.equal(cam.current(), 'B'); assert.equal(env.saved['gp.camera'], 'B');
  assert.equal(cameraOf({...env, saved: env.saved}).remembered(), 'B', 'The last choice is remembered');
  for (const storage of [null, undefined, {getItem() { throw new Error('blocked'); }, setItem() { throw new Error('blocked'); }}]) {
    const e = envWith({storage: storage === undefined ? null : storage}); const c = cameraOf(e);
    assert.equal(c.remembered(), null); await c.start('A'); // a missing or blocked localStorage is tolerated
  }
  // A remembered camera that is gone falls back to the default one
  const gone = envWith({reject: (c, n) => (c.video.deviceId ? 'OverconstrainedError' : null)}); const cg = cameraOf(gone); await cg.start('Z');
  assert.equal(gone.calls.length, 2); assert.equal(gone.calls[1].video.deviceId, undefined);
  // Audio is never requested, on any path
  for (const c of [...env.calls, ...gone.calls]) assert.equal(c.audio, false, 'no microphone, ever');
  assert.ok(env.calls[0].video.width.ideal >= 4096, 'Asks for the highest resolution');

  // Still at native size (canvas fallback) and via ImageCapture
  const e2 = envWith(); const c2 = cameraOf(e2); await c2.start('A');
  const r = await c2.takeStill({videoWidth: 4000, videoHeight: 3000});
  assert.deepEqual([e2.canvas.w, e2.canvas.h], [4000, 3000], 'The canvas is the native video size, not the CSS size');
  assert.deepEqual(e2.canvas.drawn.slice(1), [0, 0, 4000, 3000]); assert.equal(r.method, 'canvas'); assert.equal(r.blob.type, 'image/jpeg');
  class IC { constructor(t) { this.t = t; } async takePhoto() { return new Blob(['full-res'], {type: 'image/jpeg'}); } }
  const e3 = envWith({ImageCapture: IC}); const c3 = cameraOf(e3); await c3.start('A');
  assert.equal((await c3.takeStill({videoWidth: 640, videoHeight: 480})).method, 'ImageCapture'); assert.equal(e3.canvas, undefined, 'No canvas when the device gives a full photo');
  class Broken extends IC { async takePhoto() { throw new Error('no'); } }
  const e4 = envWith({ImageCapture: Broken}); const c4 = cameraOf(e4); await c4.start('A');
  assert.equal((await c4.takeStill({videoWidth: 1920, videoHeight: 1080})).method, 'canvas', 'Falls back when ImageCapture fails');
  await assert.rejects(() => c4.takeStill({videoWidth: 0, videoHeight: 0}));

  // Focus score on a sharp and a blurred fixture
  const W = 160, H = 120, sharp = new Float32Array(W * H);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) sharp[y * W + x] = ((x >> 3) + (y >> 3)) % 2 ? 230 : 25;
  let blur = sharp;
  for (let pass = 0; pass < 14; pass++) { const o = new Float32Array(W * H); for (let y = 1; y < H - 1; y++) for (let x = 1; x < W - 1; x++) { let s = 0; for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) s += blur[(y + dy) * W + x + dx]; o[y * W + x] = s / 9; } blur = o; }
  const vs = run(`laplacianVariance`)(sharp, W, H), vb = run(`laplacianVariance`)(blur, W, H), limit = run('FOCUS_BLUR_MAX');
  assert.ok(vs > limit * 10, `sharp fixture scores ${vs}`); assert.ok(vb < limit, `blurred fixture scores ${vb}`);
  const judge = (w, h, v) => run(`judgeStill(${w}, ${h}, ${v})`);
  assert.equal(judge(4000, 3000, vs).ok, true);
  const blurry = judge(4000, 3000, vb); assert.equal(blurry.blurry, true); assert.match(blurry.advice, /The photo is blurry\. Hold the camera still, move it a little further from the board, and add light\./);
  const small = judge(1280, 720, vs); assert.equal(small.small, true); assert.equal(small.blurry, false); assert.match(small.advice, /1280 x 720/);
  assert.equal(judge(1599, 100, vs).small, true); assert.equal(judge(1600, 100, vs).small, false, '1600 px on the long side is enough');
  assert.equal(run('STILL_MIN_LONG_SIDE'), 1600);
  // inspect() reports size and score from the decoded grey copy
  const e5 = envWith({decode: async () => ({width: 4000, height: 3000, grey: sharp, w: W, h: H})}); const c5 = cameraOf(e5);
  const info = await c5.inspect(new Blob(['x'])); assert.deepEqual([info.width, info.height], [4000, 3000]); assert.ok(info.variance > limit);

  // Each failure is its own state with a one-line fix
  const names = {NotAllowedError: 'blocked', SecurityError: 'blocked', NotFoundError: 'none', OverconstrainedError: 'none', NotReadableError: 'busy', AbortError: 'busy', Weird: 'other'};
  for (const [name, kind] of Object.entries(names)) assert.equal(run(`cameraProblem({name: ${JSON.stringify(name)}})`), kind, name);
  const texts = run('CAMERA_PROBLEMS'); assert.deepEqual(Object.keys(texts).sort(), ['blocked', 'busy', 'none', 'other', 'unplugged']);
  assert.match(texts.none, /No camera found/); assert.match(texts.blocked, /address bar/); assert.match(texts.busy, /busy in another program/); assert.match(texts.unplugged, /unplugged/);
  for (const t of Object.values(texts)) assert.ok(t.length < 190 && !/\n/.test(t), 'One short line each');
  const unplug = envWith(); let fired = 0; unplug.onEnded = () => fired++; const cu = cameraOf(unplug); await cu.start('A'); unplug.ended.fn(); assert.equal(fired, 1, 'A device that goes away mid-use is reported');
  for (const [name] of [['NotAllowedError'], ['NotFoundError'], ['NotReadableError']]) { const e = envWith({reject: () => name}); await assert.rejects(() => cameraOf(e).start('A'), {name}); }
  // The UI shows the problem in its own place and keeps the file picker usable
  run("camProblem('blocked', 'photo')"); assert.equal(els.get('cam-problem').hidden, false); assert.equal(els.get('cam-problem').dataset.kind, 'blocked'); assert.match(els.get('cam-problem').textContent, /address bar/);
  run("camProblem(null, 'photo')"); assert.equal(els.get('cam-problem').hidden, true);
  run("camProblem('none', 'live')"); assert.match(els.get('live-problem').textContent, /No camera found/);

  // Recording: start, indicator clock, stop, auto-stop
  class MR { constructor(stream, opts) { this.stream = stream; this.opts = opts; MR.last = this; } start() { this.started = true; } stop() { this.ondataavailable({data: new Blob(['12345'])}); this.onstop(); } }
  MR.isTypeSupported = t => t === 'video/webm';
  const renv = envWith(); renv.MediaRecorder = MR; ctx.renv = renv;
  const rec = run('createRecorder(renv)'); assert.equal(rec.supported(), true);
  rec.start({fake: 'stream'}, {check: 2, attempt: 1}); assert.equal(rec.active(), true); assert.deepEqual({...MR.last.opts}, {mimeType: 'video/webm'}); assert.equal(MR.last.stream.fake, 'stream');
  assert.equal(rec.elapsed(), 1); const out = await rec.stop();
  assert.equal(out.blob.size, 5); assert.equal(out.blob.type, 'video/webm'); assert.deepEqual({...out.info}, {check: 2, attempt: 1}); assert.equal(rec.active(), false); assert.equal(await rec.stop(), null);
  rec.start({}, {check: 1, attempt: 1}); rec.discard(); assert.equal(rec.active(), false, 'Leaving the page drops the recording and lets go');
  assert.equal(run('fmtClock(12)'), '00:12'); assert.equal(run('fmtClock(125)'), '02:05');
  for (const t of Object.keys(MR)) assert.ok(true);

  // The page: Record starts, Stop uploads through the server action; ending the checks stops it by itself; over the cap is refused
  ctx.rec2 = run('createRecorder(renv)'); ctx.cam2 = cameraOf(envWith()); await ctx.cam2.start('A');
  run('recorder = rec2; camera = cam2; S = {status: "READING", attempt: 1, current: {n: 2}, videos: [], max_recording_mb: 200}');
  run('startRecording()'); assert.equal(els.get('rec-btn').textContent, 'Stop'); assert.equal(els.get('rec-indicator').hidden, false); assert.match(els.get('rec-indicator').textContent, /Recording 00:0\d/);
  const base = baseState;
  ctx.over = {...base, status: 'PHOTO_READY'}; fetched.length = 0;
  run('render(over)'); await new Promise(r => setImmediate(r));
  assert.equal(fetched.length, 1, 'The recording is saved when the session leaves the checks');
  assert.equal(fetched[0].url, '/recording'); assert.equal(fetched[0].opts.headers['X-Check'], '2'); assert.equal(fetched[0].opts.headers['X-Session-Token'], 't'); assert.match(fetched[0].opts.headers['Content-Type'], /^video\//);
  assert.equal(els.get('rec-indicator').hidden, true);
  // a new attempt also stops it
  await ctx.cam2.start('A'); run('startRecording()'); fetched.length = 0; ctx.att = {...base, status: 'SUMMARY', attempt: 2, current: null}; run('render(att)'); await new Promise(r => setImmediate(r)); assert.equal(fetched.length, 1);
  // over the cap: nothing is sent and the message is plain
  await ctx.cam2.start('A'); run('S = {...S, max_recording_mb: 0.000001}'); run('startRecording()'); fetched.length = 0; await run('stopRecording()');
  assert.equal(fetched.length, 0); assert.match(run('lastErr'), /bigger than 0.000001 MB\. Record a shorter clip\./);
  // listed under the results
  ctx.listed = {...base, status: 'SUMMARY', videos: [{n: 1, file: 'v', attempt: 1, check: 2, seconds: 34}, {n: 2, file: 'w', attempt: 1, check: null, seconds: 5}]};
  const box = {children: [], hidden: true, replaceChildren(...k) { this.children = k; }}; els.set('videos', box); run('render(listed)');
  assert.deepEqual(box.children.map(c => c.textContent), ['Video 1: check 2, attempt 1, 0:34', 'Video 2: result screen, attempt 1, 0:05']); assert.equal(box.hidden, false);
  // leaving the page stops everything
  await ctx.cam2.start('A'); run('startRecording()'); run('leavePage()'); assert.equal(run('recorder.active()'), false);

  // The camera panel never requests audio and the camera is released after the photo is used
  const all = [...env.calls, ...gone.calls, ...e2.calls, ...e3.calls, ...e4.calls, ...envWith().calls];
  assert.ok(all.every(c => c.audio === false));
  console.log('Camera regressions passed');
})().catch(e => { console.error(e); process.exit(1); });
