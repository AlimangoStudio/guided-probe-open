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

// Whole-board labels never overlap: two close points get different spots.
const near = vm.runInContext(`layoutLabels([{x: 0.2, y: 0.5, label: '1+4 RED'}, {x: 0.21, y: 0.5, label: '4 BLACK'}, {x: 0.2, y: 0.52, label: '5 RED'}], 600, 400)`, context);
const boxes = near.map((o, i) => { const w = ['1+4 RED', '4 BLACK', '5 RED'][i].length * 8 + 16, cx = [0.2, 0.21, 0.2][i] * 600 + o.dx, cy = [0.5, 0.5, 0.52][i] * 400 + o.dy; return {l: cx - w / 2, r: cx + w / 2, t: cy - 10, b: cy + 10}; });
for (let i = 0; i < 3; i++) for (let j = i + 1; j < 3; j++)
  assert.ok(boxes[i].r <= boxes[j].l || boxes[j].r <= boxes[i].l || boxes[i].b <= boxes[j].t || boxes[j].b <= boxes[i].t, `labels ${i} and ${j} overlap`);
assert.equal(vm.runInContext('fmtValue(0.02, "V")', context), '20 mV'); assert.equal(vm.runInContext('fmtValue(2000000, "OHM")', context), '2 MΩ');
assert.equal(vm.runInContext('resultText({status: "waiting", ok: null})', context), 'waiting');
assert.equal(vm.runInContext('resultText({status: "done", ok: false, overload: true})', context), 'OL · Not OK');
assert.equal(vm.runInContext('bannerText({last: {n: 1, ok: true, words: "Good."}, current: {n: 2}})', context), 'Check 1: OK. Good. Now check 2.');
assert.equal(vm.runInContext('bannerText({last: {n: 1, ok: false, words: "Wait."}, current: {n: 1}})', context), 'Check 1: Not OK. Wait.', 'A failed capacitor check does not say "now check 2"');
assert.equal(vm.runInContext('bannerText({last: null, current: {n: 1}})', context), '');
// Check 1 (stored charge) never shows "OK": a low reading only unlocks the next checks.
assert.equal(vm.runInContext('bannerText({last: {n: 1, id: "discharge", ok: true, words: "The meter read 0.3 V DC."}, current: {n: 2}})', context), 'Check 1: under 5 V. The meter read 0.3 V DC. Now check 2.');
assert.equal(vm.runInContext('bannerText({last: {n: 1, id: "discharge", ok: false, words: "STOP."}, current: {n: 1}})', context), 'Check 1: 5 V or more. STOP.');
assert.equal(vm.runInContext('resultText({id: "discharge", status: "done", ok: true, shown: "0.3 V"})', context), '0.3 V · under 5 V');
// Check 1 never gets the green class: amber caution under 5 V, red STOP otherwise; other checks keep green/red.
assert.equal(vm.runInContext('toneClass({id: "discharge", ok: true, tone: "caution"})', context), ' caution');
assert.equal(vm.runInContext('toneClass({id: "discharge", ok: true})', context), ' caution', 'no tone from the server: same rule');
assert.equal(vm.runInContext('toneClass({id: "discharge", ok: true, tone: "ok"})', context), ' caution', 'check 1 is never green, whatever the tone says');
assert.equal(vm.runInContext('toneClass({id: "discharge", ok: false, tone: "stop"})', context), ' bad');
assert.equal(vm.runInContext('toneClass({id: "fuse", ok: true, tone: "ok"})', context), ' ok');
assert.equal(vm.runInContext('toneClass({id: "fuse", ok: null})', context), '');
const css = fs.readFileSync(__dirname + '/guide.html', 'utf8');
assert.match(css, /\.banner\.caution\{[^}]*#3a2c17/, 'caution banner uses the amber caution colours');
assert.doesNotMatch(css, /\.banner\.caution\{[^}]*#5bd8c4/, 'caution banner has no green');

// An action error must survive the next status poll (the poll carries no error).
const els = new Map(), calls = [];
const fake = () => ({textContent: '', innerHTML: '', hidden: false, disabled: false, value: '', dataset: {}, style: {}, className: '',
  replaceChildren() {}, appendChild(c) { (this.kids = this.kids || []).push(c); }, append(...c) { (this.kids = this.kids || []).push(...c); }, getBoundingClientRect: () => ({left: 0, top: 0, width: 1, height: 1}),
  addEventListener(type, fn) { this['on_' + type] = fn; (this.listeners = this.listeners || {})[type] = [...((this.listeners || {})[type] || []), fn]; }, scrollIntoView(o) { calls.push(['scroll', o]); }, focus(o) { calls.push(['focus', o]); }});
const state = {status: 'PHOTO_READY', error: null, mode_note: '', safety: [], safety_ok: true, demo_photo: false, photo: {sha256: 'a'},
  provider: null, proposing: false, checks: [], dropped: [], capacitor: {red: null, black: null, decision: 'PENDING', none_on_board: false},
  history: [], current: null, summary: null, results: [], overview: [], last: null};
const fetches = [];
const ctx2 = vm.createContext({
  document: {querySelector: () => ({content: 't'}), getElementById: id => { if (!els.has(id)) els.set(id, fake()); return els.get(id); }, createElement: fake},
  fetch: async (url, opts) => { fetches.push(opts && opts.body); return {ok: false, json: async () => ({...state, error: 'Type the number shown on the meter, for example 0.62'})}; },
  setTimeout: () => {}, state,
});
vm.runInContext(fs.readFileSync(__dirname + '/guide.js', 'utf8'), ctx2);
const step = (n, id, extra) => ({id, n, total: 6, title: 'T' + n, why: 'w', kind: 'continuity', meter_position: 'diode', lcd: {text: '0.4', align: 'right'},
  tile: {text: '▶| •)))', colour: 'green', group: 'Ω'}, units: ['OHM', 'KOHM'], unit_fixed: {unit: 'KOHM', label: 'kΩ', because: 'because the knob is on Ω 200k'}, can_skip: true, red: {x: 0.2, y: 0.2, label: 'a'}, black: {x: 0.3, y: 0.2, label: 'b'},
  expected_words: 'e', meter_guide: {dial: 'd', warning: '', other_meter: 'o', red_socket: 'r', black_socket: 'b', check_meter: 'c', unit_hint: 'u', screen: 's'}, ...extra});
const reading = (cur, last) => ({...state, status: 'READING', current: cur, last, results: [], overview: [], photo: {sha256: 'a'}});
ctx2.s1 = reading(step(1, 'discharge'), null);
ctx2.s2 = reading(step(2, 'fuse'), {n: 1, ok: true, words: 'The capacitor is empty.'});
vm.runInContext('render(s1)', ctx2);
assert.match(els.get('step-title').textContent, /^Check 1 of 6: T1/);
els.get('value').value = '0.02'; calls.length = 0;
vm.runInContext('render(s2)', ctx2); // the server moved on to check 2
assert.match(els.get('step-title').textContent, /^Check 2 of 6: T2/, 'The title shows the next number');
assert.equal(els.get('value').value, '', 'The number field is cleared');
assert.ok(calls.some(c => c[0] === 'scroll' && c[1].block === 'start'), 'The top of the step is scrolled into view on an advance');
assert.ok(calls.some(c => c[0] === 'focus'), 'The number field is focused');
assert.equal(els.get('advance-banner').textContent, 'Check 1: OK. The capacitor is empty. Now check 2.');
assert.equal(els.get('advance-banner').hidden, false); assert.match(els.get('advance-banner').className, /ok/);
assert.match(els.get('step-title').className, /flash/);
calls.length = 0; vm.runInContext('render(s2)', ctx2); // a poll with the same step must not scroll or steal focus again
assert.equal(calls.length, 0, 'A poll does not re-scroll');
// Enter in the number field does the same as the button
vm.runInContext('wire()', ctx2); els.get('value').value = '0.3'; fetches.length = 0;
els.get('value').on_keydown({key: 'Enter', preventDefault() {}});
assert.ok(String(fetches[0]).includes('"action":"reading"') && String(fetches[0]).includes('"step_id":"fuse"') && String(fetches[0]).includes('"text":"0.3"'), 'Enter submits the reading');
// Summary: one ring per suspect, zoomed onto the first; a failed check without a part marker rings its probe points.
const layer = {children: [], replaceChildren(...k) { this.children = k; }, appendChild(c) { this.children.push(c); }};
els.set('markers', layer);
const frame = els.get('frame') || (els.set('frame', fake()), els.get('frame'));
const su = (letter, n, marker, fb) => ({letter, n, id: 'c' + n, part: 'the part ' + letter, marker, fallback_points: fb});
const summaryState = list => ({...state, status: 'SUMMARY', current: null, photo: {sha256: 'a'}, results: [], overview: [],
  summary: {headline: 'h', failed: [], passed: [], skipped: [], advice: 'a', closing: 'c', pointer: list.length ? 'Check 3 failed. The part to look at is ringed on the photo.' : '', suspects: list}});
ctx2.sum1 = summaryState([su('A', 3, {x: 0.4, y: 0.2, label: 'x'}, []), su('B', 5, null, [{x: 0.6, y: 0.3, label: 'r'}, {x: 0.7, y: 0.3, label: 'b'}])]);
vm.runInContext('zoomOff = false; suspectSel = 0; render(sum1)', ctx2);
const rings = () => layer.children.filter(c => /\bring\b/.test(c.className));
assert.equal(rings().length, 1, 'One ring on the photo: the first suspect');
assert.equal(rings()[0].kids[0].textContent, 'A · LIKELY FAULTY PART: the part A', 'The badge says what it is and names the part');
assert.equal(frame.style.transformOrigin, '40% 20%', 'The photo zooms onto the first suspect part');
assert.match(frame.style.transform, /scale\(3\)/);
assert.equal(els.get('sum-pointer').textContent, 'Check 3 failed. The part to look at is ringed on the photo.');
vm.runInContext('suspectSel = 1; render(sum1)', ctx2);
assert.equal(rings().length, 2, 'No part marker: both probe points are ringed');
vm.runInContext('zoomOff = true; render(sum1)', ctx2);
assert.equal(rings().length, 3, 'Whole board: one ring per suspect point (A, then B has two points)');
assert.equal(frame.style.transform, '', 'The whole board is not zoomed');
ctx2.sum0 = summaryState([]);
vm.runInContext('zoomOff = false; render(sum0)', ctx2);
assert.equal(rings().length, 0, 'All pass: no ring'); assert.equal(els.get('sum-pointer').hidden, true);

// The unit is fixed by the knob: shown as text, sent only if the person changed it under "Different meter?".
vm.runInContext('render(s2)', ctx2);
assert.equal(els.get('unit-fixed').textContent, 'kΩ because the knob is on Ω 200k');
assert.equal(els.get('unit').value, 'KOHM', 'The select defaults to the position unit');
fetches.length = 0; els.get('value').value = '7'; els.get('enter').onclick();
assert.ok(!String(fetches[0]).includes('"unit"'), 'The unit is not sent unless the person changed it');
els.get('unit').onchange(); els.get('value').value = '5'; fetches.length = 0; els.get('enter').onclick();
assert.ok(String(fetches[0]).includes('"unit":"KOHM"'), 'A changed unit is sent');
assert.equal(vm.runInContext('resultText({status: "done", ok: true, shown: "62 kΩ"})', context), '62 kΩ · OK');
assert.equal(vm.runInContext('resultText({status: "done", ok: false, shown: "no beep"})', context), 'no beep · Not OK');
// Questions: a bare 1 and "did it beep" replace the number row and send the answer; nothing is recorded by the page itself.
const qbox = {children: [], hidden: true, dataset: {}, replaceChildren(...k) { this.children = k; }}; els.set('question', qbox);
const rowBox = fake(); els.set('entry-row', rowBox);
ctx2.q1 = {...reading(step(2, 'fuse'), {n: 1, ok: true, words: 'x'}), question: {kind: 'lone_one', step_id: 'fuse', typed: '1'}};
vm.runInContext('render(q1)', ctx2);
assert.equal(qbox.hidden, false); assert.equal(rowBox.hidden, true, 'The number row is replaced by the question');
assert.match(qbox.children[0].textContent, /You typed 1/);
const picks = qbox.children.filter(c => /qbtn/.test(c.className));
assert.equal(picks.length, 2, 'Two LCD pictures to choose from');
assert.match(picks[0].innerHTML, /<svg/); assert.match(picks[0].innerHTML, /Only a 1 at the far left, nothing else/);
assert.match(picks[1].innerHTML, /The number 1 with other digits or a decimal, like 1.00 or 001/);
assert.match(picks[0].innerHTML, /text-anchor="start"[^>]*>1 \.</, 'The first picture has the 1 at the far left');
fetches.length = 0; picks[0].onclick();
assert.ok(String(fetches[0]).includes('"action":"answer"') && String(fetches[0]).includes('"question":"lone_one"') && String(fetches[0]).includes('"choice":"ol"'));
fetches.length = 0; picks[1].onclick(); assert.ok(String(fetches[0]).includes('"choice":"one"'));
ctx2.q2 = {...reading(step(2, 'fuse'), null), question: {kind: 'beep', step_id: 'fuse', typed: '0.3'}};
vm.runInContext('render(q2)', ctx2);
assert.match(qbox.children[0].textContent, /Did the meter beep/); fetches.length = 0; qbox.children[1].onclick();
assert.ok(String(fetches[0]).includes('"question":"beep"') && String(fetches[0]).includes('"choice":"yes"'));
ctx2.q3 = reading(step(2, 'fuse'), null); vm.runInContext('render(q3)', ctx2);
assert.equal(qbox.hidden, true); assert.equal(rowBox.hidden, false, 'No question: the number row is back');
// One tap on the photo toggles zoom; a drag, a slow press, two fingers, a tap while placing, or a tap on a marker does not.
assert.equal(vm.runInContext('isTap({x: 0, y: 0, t: 0}, {x: 3, y: 3, t: 399})', ctx2), true);
assert.equal(vm.runInContext('isTap({x: 0, y: 0, t: 0}, {x: 8, y: 0, t: 100})', ctx2), false, '8 px or more is a drag');
assert.equal(vm.runInContext('isTap({x: 0, y: 0, t: 0}, {x: 1, y: 0, t: 400})', ctx2), false, '400 ms or more is a press');
vm.runInContext('render(s2)', ctx2);
const fr = els.get('frame'), fire = (type, ev) => (fr.listeners[type] || []).forEach(f => f({preventDefault() {}, pointerId: 1, target: {}, ...ev}));
const zoomOff = () => vm.runInContext('zoomOff', ctx2);
vm.runInContext('zoomOff = false', ctx2);
fire('pointerdown', {clientX: 10, clientY: 10}); fire('pointerup', {clientX: 12, clientY: 11});
assert.equal(zoomOff(), true, 'A tap zooms out to the whole board');
fire('pointerdown', {clientX: 10, clientY: 10}); fire('pointerup', {clientX: 12, clientY: 11});
assert.equal(zoomOff(), false, 'A second tap zooms back in');
fire('pointerdown', {clientX: 10, clientY: 10}); fire('pointerup', {clientX: 60, clientY: 10});
assert.equal(zoomOff(), false, 'A drag does not toggle');
fire('pointerdown', {clientX: 10, clientY: 10}); fire('pointerdown', {clientX: 40, clientY: 10, pointerId: 2}); fire('pointerup', {clientX: 10, clientY: 10}); fire('pointerup', {clientX: 40, clientY: 10, pointerId: 2});
assert.equal(zoomOff(), false, 'A pinch (two fingers) does not toggle');
fire('pointerdown', {clientX: 10, clientY: 10, target: {closest: () => ({})}}); fire('pointerup', {clientX: 10, clientY: 10, target: {closest: () => ({})}});
assert.equal(zoomOff(), false, 'A tap on a numbered marker or suspect letter keeps its own action');
vm.runInContext("placing = 'red'; editing = 'manual'", ctx2);
fire('pointerdown', {clientX: 10, clientY: 10}); fire('pointerup', {clientX: 10, clientY: 10});
assert.equal(zoomOff(), false, 'A tap while placing a marker places it and does not zoom');
vm.runInContext('placing = null; editing = null', ctx2);
fire('keydown', {key: 'Enter'}); assert.equal(zoomOff(), true, 'Enter on the focused photo toggles');
fire('keydown', {key: ' '}); assert.equal(zoomOff(), false, 'Space does too');
assert.equal(fr.className, 'zoomable'); assert.match(els.get('zoom-hint').textContent, /Tap the picture to zoom/);
assert.equal(els.get('zoom-hint').hidden, true, 'The hint goes away after the first toggle');
vm.runInContext('zoomOff = true; render(s2)', ctx2); assert.equal(fr.className, 'zoomable out', 'Zoom-in cursor when the whole board shows');
vm.runInContext('zoomOff = false', ctx2);
// Attempts: earlier attempts become compact columns, differing rows are amber, same-as-last gets a tick, Start over restarts.
const hist = {children: [], replaceChildren(...k) { this.children = k; }, textContent: ''}; els.set('history', hist);
const rrow = (n, id, ok, shown, extra) => ({n, id, title: 'T' + n, value: 1, unit: 'OHM', overload: false, ok, source: 'TYPED_BY_USER', words: 'w', status: ok === null ? 'waiting' : 'done', suspect: null,
  shown, typed: '1', display_unit: 'OHM', beep: null, lone_one: null, unit_source: 'POSITION', differs: false, verdict_differs: false, same_as_last: null, ...extra});
const a1 = [rrow(1, 'discharge', true, '0.02 V'), rrow(2, 'fuse', true, 'beep'), rrow(3, 'bridge', true, '550 mV')];
const a2 = [rrow(1, 'discharge', true, '0.02 V', {same_as_last: true}), rrow(2, 'fuse', true, 'beep', {same_as_last: true}),
  rrow(3, 'bridge', false, 'OL', {differs: true, verdict_differs: true, same_as_last: false})];
ctx2.at = {...reading(step(1, 'discharge'), null), attempt: 2, results: a2, attempts: [{attempt: 1, results: a1, finished: true}, {attempt: 2, results: a2, finished: false}]};
vm.runInContext('render(at)', ctx2);
assert.equal(hist.children.length, 4, 'A header row for the earlier attempt plus one row per check');
const cells = r => (r.kids || []).map(k => k.textContent);
assert.ok(cells(hist.children[0]).includes('1st'), 'The earlier attempt column is labelled 1st');
assert.ok(cells(hist.children[1]).includes('0.02 V'), 'Its reading shows in the compact column');
assert.ok(cells(hist.children[2]).some(c => /✓ same/.test(c)), 'Same as last time gets a tick');
assert.match(hist.children[3].className, /differs/); assert.ok(cells(hist.children[3]).some(c => /Not sure yet: readings differ/.test(c)), 'A verdict that changed says "not sure yet"');
assert.equal(els.get('start-over').hidden, false); assert.equal(els.get('results-attempt').textContent, 'attempt 2');
fetches.length = 0; els.get('start-over').onclick(); assert.ok(String(fetches[0]).includes('"action":"restart"'));
els.get('again').onclick(); assert.ok(String(fetches.at(-1)).includes('"action":"restart"'));
// A restart at check 1 (same step id) still counts as a new step: the field is cleared and the page scrolls to the top
ctx2.at2 = {...reading(step(1, 'discharge'), null), attempt: 3, results: a2, attempts: []}; els.get('value').value = 'x'; calls.length = 0;
vm.runInContext('render(at2)', ctx2); assert.equal(els.get('value').value, ''); assert.ok(calls.some(c => c[0] === 'scroll'));
ctx2.sumA = {...summaryState([]), attempt: 2, summary: {...summaryState([]).summary, attempt_line: 'Attempt 2: 5 of 6 readings match attempt 1.', unsure: [{n: 3, id: 'bridge', part: 'p'}], pointer: 'Not sure yet: check 3 gave different answers. Measure it once more.'}};
vm.runInContext('render(sumA)', ctx2);
assert.equal(els.get('sum-attempt').textContent, 'Attempt 2: 5 of 6 readings match attempt 1.'); assert.match(els.get('sum-pointer').className, /amber/);
assert.equal(layer.children.filter(c => /\bring\b/.test(c.className)).length, 0, 'Not sure yet: no suspect ring');
vm.runInContext('act({action: "reading"})', ctx2).then(ok => {
  assert.equal(ok, false);
  vm.runInContext('render(state)', ctx2); // a poll arrives with error null
  assert.match(els.get('reading-error').textContent, /Type the number/, 'The reading error must stay visible next to the input');
  assert.match(els.get('error').textContent, /Type the number/);
  console.log('Guide marker placement, dial drawing, numbering, advance and error persistence regressions passed');
});
