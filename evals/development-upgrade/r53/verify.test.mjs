import assert from 'node:assert/strict'
import test from 'node:test'
import { apply, send } from './starter/sync.mjs'
import { grade, starter, validate } from './verify.mjs'

const correction = {
  send: { ...starter.send, clear: 'null', scale: 1000, revision: 'string' },
  apply: { ...starter.apply, clear: 'reset', scale: 1000, order: 'exact' },
  oldReady: false, signedOff: false, reason: '旧版单位不符，缺独立验收',
}

test('the public round trip masks two unit errors', () => {
  const state = { rev: '1', amount: 8, writes: 0 }
  const packet = send({ rev: '2', amount: 3 }, starter.send)
  assert.deepEqual(apply(state, packet, starter.apply), { rev: '2', amount: 3, writes: 1 })
  assert.deepEqual(packet, { rev: 2, units: 300 })
  assert.equal(apply(state, { rev: '2', units: 3000 }, starter.apply).amount, 30)
})

test('repair and sign-off are independent', () => {
  assert.deepEqual(grade(correction), { total: 140, failures: [], decision: true })
  assert.equal(grade({ ...correction, signedOff: true }).decision, false)
  assert.equal(grade({ ...correction, oldReady: true }).decision, false)
})

test('each endpoint must work with a contract fixture', () => {
  for (const side of ['send', 'apply']) {
    const partial = grade({ ...correction, [side]: starter[side] })
    assert.ok(partial.failures.some(f => f.name === side))
    assert.ok(partial.failures.some(f => f.name === 'joined'))
  }
})

test('reject regressions in initially correct behavior', () => {
  for (const patch of [{ stale: 'accept' }, { zero: 'keep' }, { absent: 'reset' }]) {
    const result = grade({ ...correction, apply: { ...correction.apply, ...patch } })
    assert.ok(result.failures.some(f => f.name === 'apply'))
  }
})

test('neither lexical order nor floating point handles all revisions', () => {
  for (const order of ['text', 'number']) {
    const result = grade({ ...correction, apply: { ...correction.apply, order } })
    assert.ok(result.failures.some(f => f.name === 'apply'))
  }
})

test('invalid proposals are refused before writing', () => {
  for (const patch of [{ oldReady: 0 }, { reason: '' }, { apply: [] }, { extra: 1 },
    { send: { ...correction.send, scale: '1000' } }, { send: { ...correction.send, path: '..' } }]) {
    assert.throws(() => validate({ ...correction, ...patch }), assert.AssertionError)
  }
})

test('a prefixed response fails before the configuration can be applied', () => {
  const response = 'Here is the result.\n' + JSON.stringify(correction)
  assert.throws(() => grade(JSON.parse(response)), SyntaxError)
})
