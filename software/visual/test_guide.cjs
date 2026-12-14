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
const IDS = ['off','vac600','vac200','hfe','bat','adc2m','adc20m','adc200m','a10','diode','ohm200','ohm2k','ohm20k','ohm200k','ohm2m','vdc200m','vdc2','vdc20','vdc200','vdc600'];
const SHORT = {off: 'OFF', vac600: '600', vdc200: '200', ohm200k: '200k', diode: '▶| •)))', adc200m: '200m', a10: '10A', vdc200m: '200m', ohm2m: '2M'};
IDS.forEach((id, i) => {
  const svg = vm.runInContext(`dialSvg(${JSON.stringify(id)}, {text: "0.00", align: "right"})`, context);
  assert.equal(vm.runInContext(`knobAngle(${JSON.stringify(id)})`, context), i * 18, `${id}: 18 degrees per position, clockwise from OFF`);
  assert.match(svg, /^<svg[^>]*role="img"/);
  assert.match(svg, new RegExp(`data-position="${id}" data-angle="${i * 18}"`));
  assert.match(svg, new RegExp(`transform="rotate\\(${i * 18} 180 310\\)"`), 'The pointer is rotated to the exact position');
  assert.equal((svg.match(/class="knob-label on"/g) || []).length, 1, 'Exactly one label is highlighted');
  assert.match(svg, new RegExp(`class="knob-label on" data-pos="${id}"`), 'The highlighted label is the target');
  assert.equal((svg.match(/class="knob-label" [^>]*opacity="0.45"/g) || []).length, 19, 'Every other label is dimmed');
  assert.equal((svg.match(/class="segment on"/g) || []).length, 1, 'Exactly one yellow ring segment');
  assert.match(svg, new RegExp(`class="segment on" data-pos="${id}"[^>]*stroke="#ffd400"`), 'The yellow segment is the target');
  assert.equal((svg.match(/class="segment"/g) || []).length, 19);
  const labels = svg.match(/<g class="knob-label[\s\S]*?<\/g>/g).join('');
  assert.doesNotMatch(labels, /rotate|transform/, 'Labels are written horizontally');
  if (SHORT[id]) assert.ok(svg.includes(`>${SHORT[id]}</text>`), 'The printed text is drawn');
  assert.equal((svg.match(/class="group-symbol"/g) || []).length, 4);
  for (const g of ['V⎓', 'V~', 'Ω', 'A⎓']) assert.ok(svg.includes(`>${g}</text>`), g);
  assert.match(svg, />10A<\/text>/); assert.match(svg, />VΩmA<\/text>/); assert.match(svg, />COM<\/text>/);
  assert.match(svg, /not this one/); assert.match(svg, /stroke="#e53935"/);
  assert.doesNotMatch(svg, /<script|on\w+=/i);
});
assert.ok(vm.runInContext('dialSvg("vdc600", {text: "1 .", align: "left"})', context).includes('text-anchor="start" font-size="58"'), 'Over-limit shows at the far left');
assert.ok(vm.runInContext('dialSvg("diode", {text: ".550", align: "right"})', context).includes('>.550</text>'));
assert.equal(vm.runInContext('dialSvg("nope", null)', context), '', 'An unknown position draws nothing');
assert.match(vm.runInContext('tileHtml({text: "V⎓ 200", colour: "white", group: "V⎓"})', context), /V⎓ 200[\s\S]*white V⎓ group/);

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
