// node examples/experience/check.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { parse, Reader } from './reader.mjs';

const load = name => parse(readFileSync(new URL('../../experience_' + name + '.json', import.meta.url), 'utf8'));
const trace = load('trace');
const vectors = load('vectors');
const legacy = reader => reader.query('import', 'v1', 'sku', 'legacy');
assert.equal(trace.length, 35);
assert.equal(vectors.length, 30);

for (const [cursor, online, revision, scope, environment, status, reason, basis] of vectors) {
  const reader = new Reader();
  reader.sync(cursor, trace.slice(0, cursor));
  if (!online) reader.disconnect();
  assert.deepEqual(reader.query('import', revision, scope, environment), {
    stream: 'experience-02', cursor, method: 'import', revision, scope, environment, status, reason, basis,
  });
}
console.log('35 events · 30 decisions · 9 fields each matched');

// Three reports concern trials by A (including one passed on by lab-b).
// Only e27 supplies a trial by B. Check both orders and repeated IDs.
const reports = ['e22', 'e23', 'e25', 'e27'];
let accepted = 0;
let rejected = 0;
for (const first of reports) {
  for (const second of reports) {
    const reader = new Reader();
    const events = trace.slice(0, 28);
    events[27] = { ...events[27], reports: [first, second] };
    if ((first === 'e27') !== (second === 'e27')) {
      reader.sync(28, events);
      accepted++;
    } else {
      assert.throws(() => reader.sync(28, events), /same operator/);
      assert.deepEqual(legacy(reader), {
        stream: 'experience-02', cursor: 27, method: 'import', revision: 'v1', scope: 'sku',
        environment: 'legacy', status: 'HOLD', reason: 'stale', basis: null,
      });
      assert.throws(() => reader.sync(27, []), /head/);
      reader.sync(28, [trace[27]]);
      rejected++;
    }
    assert.equal(legacy(reader).basis, 'e28');
    assert.equal(legacy(reader).status, 'BLOCK');
    assert.equal(reader.query('import', 'v1', 'sku', 'clean').status, 'ALLOW');
    assert.equal(reader.query('import', 'v1', 'quantity', 'legacy').status, 'ALLOW');
  }
}
assert.deepEqual([accepted, rejected], [6, 10]);
console.log('16 ordered stop pairs · 6 accepted · 10 stale at 27 · 10 recovered at 28');

// Same computed value, different exact SKU. The failure still reproduces
// within each lab, but the two reports no longer support the same stop.
const different = structuredClone(trace.slice(0, 28));
different[25].input = different[26].expected = '000123';
const changed = new Reader();
assert.throws(() => changed.sync(28, different), /different inputs/);
assert.equal(legacy(changed).cursor, 27);
assert.equal(legacy(changed).reason, 'stale');

// An incomplete refresh, a disconnect, a reordered redelivery and a conflict.
const back = new Reader();
back.sync(28, trace.slice(0, 20));
assert.equal(legacy(back).reason, 'stale');
back.sync(28, trace.slice(20, 28));
back.disconnect();
assert.equal(legacy(back).reason, 'stale');
back.sync(28, [Object.fromEntries(Object.entries(trace[27]).reverse())]);
assert.equal(legacy(back).reason, 'stopped');
// A decode error on a previously fresh reader must also put it on hold.
assert.throws(() => back.sync(28, '[{"seq":28,"seq":28}]'), /duplicate/);
assert.equal(legacy(back).reason, 'stale');
back.sync(28, '[]');
assert.equal(legacy(back).basis, 'e28');
assert.throws(() => back.sync(28, [{ ...trace[27], reports: ['e27', 'e22'] }]), /conflicting/);
assert.equal(legacy(back).reason, 'stale');

assert.throws(() => parse('[{"id":"a","\\u0069d":"b"}]'), /duplicate/);
assert.throws(() => parse('{"seq":1.0}'), /integer/);
assert.throws(() => parse('{"actual":7e0}'), /integer/);
assert.deepEqual(parse('[{"input":"1e3","id":"a:b"}]'), [{ input: '1e3', id: 'a:b' }]);
console.log('Different inputs, resynchronization and JSON controls passed');
