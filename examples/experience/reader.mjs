// Offline reader for the synthetic experience-02 catalog. No network or Python.
import { isDeepStrictEqual } from 'node:util';

const stream = 'experience-02';
const groups = new Map([['lab-a', 'A'], ['lab-a2', 'A'], ['lab-b', 'B']]);
const tuple = ['method', 'revision', 'scope', 'environment'];
const common = ['stream', 'seq', 'id', 'actor', 'kind'];

function requireThat(ok, message) {
  if (!ok) throw new Error(message);
}

// JSON.parse collapses repeated names. Compare the property count with the
// number of colons outside strings, including escaped spellings of the same key.
export function parse(text) {
  let fields = 0;
  const result = JSON.parse(text, (_, value) => {
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      fields += Object.keys(value).length;
    }
    if (typeof value !== 'number') return value;
    requireThat(Number.isSafeInteger(value), 'expected a safe integer');
    return value === 0 ? 0 : value;
  });
  const tokens = text.replace(/"(?:\\.|[^"\\])*"/gu, '');
  requireThat(fields === tokens.split(':').length - 1, 'duplicate JSON key');
  requireThat(!/\d[.eE]/.test(tokens), 'expected integer tokens');
  return result;
}

function checkShape(event) {
  const schema = new Map([
    ['knowledge', ['source', 'scope', 'rule']],
    ['register', ['author', ...tuple, 'knowledge', ...(event.revision === 'v2' ? ['parent', 'fix'] : [])]],
    ['trial', [null, 'target', 'mode', 'input']],
    ['report', [null, 'trial', 'expected', 'actual']],
    ['approve', ['reviewer', 'target', 'samples']],
    ['stop', ['reviewer', 'target', 'reports']],
    ['revoke', ['source', 'knowledge']],
  ]);
  requireThat(schema.has(event.kind), 'unknown kind');
  const [actor, ...extra] = schema.get(event.kind);
  const keys = [...common, ...extra];
  requireThat(Object.keys(event).length === keys.length &&
    keys.every(k => Object.hasOwn(event, k)), 'unexpected field set');
  requireThat(actor ? actor === event.actor : groups.has(event.actor), 'wrong actor');
  requireThat(event.stream === stream && typeof event.id === 'string' &&
    /^[\x00-\x7f]+$/.test(event.id), 'bad stream or ID');
  requireThat(Number.isSafeInteger(event.seq) && event.seq > 0, 'invalid sequence');
}

function sameTarget(left, right) {
  return tuple.every(key => left[key] === right[key]);
}

function evaluate(target, input) {
  const numeric = target.scope === 'quantity';
  const valid = numeric ? /^\d{1,15}$/ : /^[a-zA-Z0-9]{1,64}$/;
  requireThat(typeof input === 'string' && valid.test(input), 'invalid input');
  if (numeric) return [Number(input), Number(input)];
  const strips = target.revision === 'v1' && target.environment === 'legacy' && /^\d+$/.test(input);
  return [input, strips ? input.replace(/^0+(?=\d)/, '') : input];
}

// The short fixture makes it practical to derive decisions directly from the
// accepted prefix. There is no second, mutable copy of a registration's state.
export class Reader {
  #log = new Map();
  #head = 0;
  #fresh = false;

  disconnect() { this.#fresh = false; }

  sync(head, events) {
    this.disconnect();
    if (typeof events === 'string') events = parse(events);
    requireThat(Array.isArray(events), 'expected an event array');
    requireThat(Number.isSafeInteger(head) && head >= this.#head, 'head went backwards');
    this.#head = head;
    for (const item of events) {
      const event = structuredClone(item);
      checkShape(event);
      if (this.#log.has(event.id)) {
        requireThat(isDeepStrictEqual(event, this.#log.get(event.id)), 'conflicting redelivery');
        continue;
      }
      requireThat(event.seq === this.#log.size + 1 && event.seq <= head, 'unexpected sequence');
      this.#validate(event);
      this.#log.set(event.id, event);
    }
    this.#fresh = this.#log.size === head;
  }

  #ref(id, kind) {
    const event = this.#log.get(id);
    requireThat(event?.kind === kind, 'missing ' + kind);
    return event;
  }

  #rows(kind) {
    return [...this.#log.values()].filter(e => e.kind === kind);
  }

  #registration(query) {
    return this.#rows('register').find(r => sameTarget(r, query));
  }

  #revoked(knowledge) {
    return this.#rows('revoke').find(r => r.knowledge === knowledge);
  }

  #reports(target) {
    return this.#rows('report').filter(r => this.#ref(r.trial, 'trial').target === target);
  }

  #decision(target) {
    if (!target) return ['HOLD', 'unknown', null];
    const revoked = this.#revoked(target.knowledge);
    if (revoked) return ['BLOCK', 'revoked', revoked.id];
    const stop = this.#rows('stop').find(s => s.target === target.id);
    if (stop) return ['BLOCK', 'stopped', stop.id];
    const bad = this.#reports(target.id).find(r => r.actual !== r.expected);
    if (bad) return ['HOLD', 'counterexample', bad.id];
    const approval = this.#rows('approve').find(a => a.target === target.id);
    if (approval) return ['ALLOW', 'approved', approval.id];
    return ['HOLD', 'pending', target.id];
  }

  query(method, revision, scope, environment) {
    const target = { method, revision, scope, environment };
    const [status, reason, basis] = this.#fresh
      ? this.#decision(this.#registration(target)) : ['HOLD', 'stale', null];
    return { stream, cursor: this.#log.size, ...target, status, reason, basis };
  }


  #validate(e) {
    if (e.kind === 'knowledge') {
      requireThat((e.scope === 'sku' && e.rule === 'preserve_text') ||
        (e.scope === 'quantity' && e.rule === 'integer'), 'unknown rule');
      return;
    }
    if (e.kind === 'register' || e.kind === 'revoke') {
      const rule = this.#ref(e.knowledge, 'knowledge');
      requireThat(!this.#revoked(rule.id), 'withdrawn knowledge');
      if (e.kind === 'revoke') return;
      requireThat(!this.#registration(e) && e.scope === rule.scope && e.method === 'import' &&
        ['legacy', 'clean'].includes(e.environment), 'invalid registration');
      if (e.revision === 'v1') return;
      const parent = this.#ref(e.parent, 'register');
      const [, reason, basis] = this.#decision(parent);
      requireThat(e.revision === 'v2' && e.scope === 'sku' && parent.knowledge === e.knowledge &&
        sameTarget(parent, { ...e, revision: 'v1' }) && reason === 'stopped' &&
        this.#ref(basis, 'stop').reports.includes(e.fix), 'invalid successor');
      return;
    }
    // Existing trials can acquire reports even after a stop or withdrawal.
    if (e.kind === 'report') {
      const trial = this.#ref(e.trial, 'trial');
      const [expected, actual] = evaluate(this.#ref(trial.target, 'register'), trial.input);
      requireThat(expected === e.expected && actual === e.actual, 'incorrect result');
      requireThat(e.actor === trial.actor || this.#rows('report').some(r => r.trial === trial.id),
        'first report must come from the trial lab');
      return;
    }

    const target = this.#ref(e.target, 'register');
    const [status, reason] = this.#decision(target);
    requireThat(status !== 'BLOCK', 'target blocked');
    if (e.kind === 'trial') {
      requireThat(e.mode === 'test' || (e.mode === 'use' && status === 'ALLOW'), 'invalid trial mode');
      evaluate(target, e.input);
    } else if (e.kind === 'stop') {
      requireThat(reason === 'counterexample' && Array.isArray(e.reports) && e.reports.length === 2,
        'stop requires a held target and two reports');
      const [a, b] = e.reports.map(id => {
        const r = this.#ref(id, 'report');
        const trial = this.#ref(r.trial, 'trial');
        requireThat(trial.target === target.id && r.actual !== r.expected, 'wrong failure');
        return trial;
      });
      requireThat(a.input === b.input, 'different inputs');
      requireThat(groups.get(a.actor) !== groups.get(b.actor), 'same operator');
    } else if (e.kind === 'approve') {
      requireThat(reason === 'pending' && Array.isArray(e.samples), 'invalid approval');
      this.#approve(target, e.samples);
    }
  }

  #approve(target, samples) {
    const required = target.scope === 'sku' ? ['12345', 'A102'] : ['07', '12'];
    let challenge = required[0];
    if (target.revision === 'v2') {
      const fix = this.#ref(target.fix, 'report');
      challenge = this.#ref(fix.trial, 'trial').input;
      required.push('00007');
      for (const r of this.#reports(target.parent)) {
        if (r.actual !== r.expected) required.push(this.#ref(r.trial, 'trial').input);
      }
    }
    const operators = new Set();
    for (const r of this.#reports(target.id)) {
      const t = this.#ref(r.trial, 'trial');
      if (t.input === challenge && r.expected === r.actual) operators.add(groups.get(t.actor));
    }
    requireThat(operators.size === 2, 'challenge missing an operator');
    requireThat(required.every(input => samples.includes(input)), 'missing regression sample');
    for (const input of samples) {
      const [expected, actual] = evaluate(target, input);
      requireThat(expected === actual, 'sample failed');
    }
  }
}
