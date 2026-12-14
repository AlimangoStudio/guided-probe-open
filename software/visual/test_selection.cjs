const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const elements = new Map();
function element(id) {
  if (!elements.has(id)) elements.set(id, {value: '', dataset: {}, replaceChildren(...children) {
    this.children = children;
    this.value = children[0]?.value || '';
  }});
  return elements.get(id);
}
const context = vm.createContext({
  document: {querySelector: () => ({content: 'synthetic-token'}), getElementById: element,
    querySelectorAll: () => [], createElement: () => ({}), activeElement: null},
  fetch: () => new Promise(() => {}), setTimeout: () => {},
});
vm.runInContext(fs.readFileSync(__dirname + '/app.js', 'utf8'), context);
const state = {step: 'first', sequence: {revision: 1, tests: [
  {id: 'first'}, {id: 'second'}], skipped: [], alternatives: [], events: []}};
context.state = state;
vm.runInContext('renderExpert(state)', context);
assert.equal(element('expert-test').value, 'first');
element('expert-test').value = 'second';
element('expert-test').onchange?.();
vm.runInContext('renderExpert(state)', context);
assert.equal(element('expert-test').value, 'second', 'Polling must preserve the technician selection after blur');
state.sequence.revision++;
vm.runInContext('renderExpert(state)', context);
assert.equal(element('expert-test').value, 'first', 'Changed plans must discard stale selections');
console.log('Expert selection polling regression passed');
