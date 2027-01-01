// Run with Node from any directory. The two intermediate snapshots
// deliberately preserve the failures observed during the handoff.
import assert from 'node:assert/strict'
import { pack as oldPack } from './base/send.mjs'
import { unpack as oldUnpack } from './base/read.mjs'
import { relay as oldRelay } from './base/relay.mjs'
import { pack } from './fixed/send.mjs'
import { unpack } from './fixed/read.mjs'
import { relay } from './fixed/relay.mjs'

function measure(send, forward, read) {
  const passes = { send: 0, read: 0, relay: 0, joined: 0 }
  for (let ticks = 0; ticks <= 240; ticks++) {
    const ms = ticks * 250
    const fixture = Object.freeze({ delayTicks: ticks })
    const actual = Object.freeze(send(ms))
    const isExpected = x => x.delayTicks === ticks && Object.keys(x).length === 1
    if (isExpected(actual)) passes.send++
    if (read(fixture) === ms) passes.read++
    if (isExpected(forward(fixture))) passes.relay++
    if (read(forward(actual)) === ms) passes.joined++
  }
  return passes
}

const baseline = measure(oldPack, oldRelay, oldUnpack)
const endpoints = measure(pack, oldRelay, unpack)
const integrated = measure(pack, relay, unpack)
assert.equal(oldUnpack(oldRelay(oldPack(1000))), 1000)
assert.deepEqual(baseline, { send: 1, read: 1, relay: 240, joined: 240 })
assert.deepEqual(endpoints, { send: 241, read: 241, relay: 240, joined: 240 })
assert.deepEqual(pack(0), { delayTicks: 0 })
assert.deepEqual(oldRelay(pack(0)), { delayTicks: 4 })
assert.equal(unpack(oldRelay(pack(0))), 1000)
assert.deepEqual(integrated, { send: 241, read: 241, relay: 241, joined: 241 })

const invalidMs = [-250, 1, 249, 60001, 60250, 0.5, '250', true, false, null, {}, []]
const invalidMessages = [
  {}, null, [], false, 1, '2', { delayTicks: 0, extra: 1 },
  ...[-1, 241, 2.5, '1', true, false, null, [], {}].map(delayTicks => ({ delayTicks })),
]
for (const ms of invalidMs) assert.throws(() => pack(Object.freeze(ms)), RangeError)
for (const msg of invalidMessages) {
  Object.freeze(msg)
  assert.throws(() => unpack(msg), RangeError)
  const forwarded = relay(msg)
  assert.throws(() => unpack(forwarded), RangeError)
}
console.table({ baseline, endpoints, integrated })
console.log('Invalid samples:', invalidMs.length + invalidMessages.length, 'via relay:', invalidMessages.length)
