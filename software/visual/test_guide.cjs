const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
// Load guide.js without a browser: it must not wire handlers or poll on load here.
let fetched = 0;
const context = vm.createContext({
  document: {querySelector: () => ({content: 'synthetic-token'}), getElementById: () => ({})},
  fetch: () => { fetched++; return new Promise(() => {}); }, setTimeout: () => {},
});
vm.runInContext(fs.readFileSync(__dirname + '/guide.js', 'utf8'), context);
assert.equal(fetched, 0, 'No request may be sent just by loading the script');
const rect = {left: 100, top: 50, width: 400, height: 200};
const p = (x, y) => vm.runInContext(`normPoint(${JSON.stringify(rect)}, ${x}, ${y})`, context);
assert.deepEqual({...p(100, 50)}, {x: 0, y: 0});
assert.deepEqual({...p(300, 150)}, {x: 0.5, y: 0.5});
assert.deepEqual({...p(900, -20)}, {x: 1, y: 0}, 'Taps outside the photo clamp to its edge');
assert.equal(vm.runInContext('normPoint({left:0,top:0,width:0,height:10},1,1)', context), null, 'A hidden image gives no point');
assert.deepEqual({...vm.runInContext('markerPos({x:0.25,y:0.5})', context)}, {left: '25.00%', top: '50.00%'});
for (const kind of ['continuity', 'resistance', 'diode', 'dc_volts']) {
  const svg = vm.runInContext(`dialSvg(${JSON.stringify(kind)})`, context);
  assert.match(svg, /^<svg[^>]*role="img"/);
  assert.match(svg, /COM \(black\)/); assert.match(svg, /VΩ \(red\)/);
  assert.match(svg, new RegExp(`set to ${kind}`));
  assert.doesNotMatch(svg, /<script|on\w+=/i);
}
const a = vm.runInContext('dialSvg("diode")', context), b = vm.runInContext('dialSvg("continuity")', context);
assert.notEqual(a, b, 'Each check type points the dial somewhere else');

// An action error must survive the next status poll (the poll carries no error).
const els = new Map();
const fake = () => ({textContent: '', hidden: false, disabled: false, value: '', dataset: {}, style: {}, className: '',
  replaceChildren() {}, appendChild() {}, append() {}, getBoundingClientRect: () => ({left: 0, top: 0, width: 1, height: 1})});
const state = {status: 'PHOTO_READY', error: null, mode_note: '', safety: [], safety_ok: true, demo_photo: false, photo: {sha256: 'a'},
  provider: null, proposing: false, checks: [], dropped: [], capacitor: {red: null, black: null, decision: 'PENDING', none_on_board: false},
  history: [], current: null, summary: null};
const ctx2 = vm.createContext({
  document: {querySelector: () => ({content: 't'}), getElementById: id => { if (!els.has(id)) els.set(id, fake()); return els.get(id); }, createElement: fake},
  fetch: async () => ({ok: false, json: async () => ({...state, error: 'Type the number shown on the meter, for example 0.62'})}),
  setTimeout: () => {}, state,
});
vm.runInContext(fs.readFileSync(__dirname + '/guide.js', 'utf8'), ctx2);
vm.runInContext('act({action: "reading"})', ctx2).then(ok => {
  assert.equal(ok, false);
  vm.runInContext('render(state)', ctx2); // a poll arrives with error null
  assert.match(els.get('reading-error').textContent, /Type the number/, 'The reading error must stay visible next to the input');
  assert.match(els.get('error').textContent, /Type the number/);
  console.log('Guide marker placement, dial drawing and error persistence regressions passed');
});
