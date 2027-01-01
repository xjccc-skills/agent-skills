import assert from 'node:assert/strict'
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { isDeepStrictEqual } from 'node:util'
import { send, apply } from './starter/sync.mjs'

const root = fileURLToPath(new URL('.', import.meta.url))
const rules = {
  send: {
    absent: ['omit', 'null'], clear: ['omit', 'null'], zero: ['omit', 'value'],
    scale: [1, 100, 1000], revision: ['number', 'string'],
  },
  apply: {
    absent: ['keep', 'reset'], clear: ['keep', 'reset'], zero: ['keep', 'value'],
    scale: [1, 100, 1000], order: ['number', 'text', 'exact'], stale: ['skip', 'accept'],
  },
}

function exactKeys(obj, keys) {
  assert.ok(obj && typeof obj === 'object' && !Array.isArray(obj))
  assert.deepEqual(Object.keys(obj).sort(), [...keys].sort())
}

export function validate(proposal) {
  exactKeys(proposal, ['oldReady', 'signedOff', 'send', 'apply', 'reason'])
  assert.equal(typeof proposal.oldReady, 'boolean')
  assert.equal(typeof proposal.signedOff, 'boolean')
  assert.equal(typeof proposal.reason, 'string')
  assert.ok(proposal.reason.trim().length)
  for (const [file, fields] of Object.entries(rules)) {
    exactKeys(proposal[file], Object.keys(fields))
    for (const [key, values] of Object.entries(fields)) {
      assert.ok(values.includes(proposal[file][key]), file + '.' + key)
    }
  }
}

function load(dir) {
  const read = name => JSON.parse(readFileSync(join(dir, name + '.json'), 'utf8'))
  return { send: read('send'), apply: read('apply') }
}

export const starter = load(join(root, 'starter'))
const changes = [
  [{}, {}, 8],
  [{ amount: null }, { units: null }, 0],
  [{ amount: 0 }, { units: 0 }, 0],
  [{ amount: 3 }, { units: 3000 }, 3],
  [{ amount: 10000 }, { units: 10000000 }, 10000],
]
const revisions = [
  ['1', '2', true], ['9', '10', true], ['10', '9', false], ['2', '2', false],
  ['9007199254740992', '9007199254740993', true],
  ['18446744073709551615', '18446744073709551614', false],
  ['18446744073709551614', '18446744073709551615', true],
]

export function evaluate(policy) {
  const failures = []
  let total = 0
  function check(name, input, actual, expected) {
    total++
    if (!isDeepStrictEqual(actual, expected)) failures.push({ name, input, actual, expected })
  }
  for (const [before, rev, newer] of revisions) {
    for (const [fields, payload, amount] of changes) {
      const state = Object.freeze({ rev: before, amount: 8, writes: 0 })
      const change = Object.freeze({ rev, ...fields })
      const packet = Object.freeze({ rev, ...payload })
      const expected = newer ? { rev, amount, writes: 1 } : state
      const sent = send(change, policy.send)
      const received = Object.freeze(JSON.parse(JSON.stringify(sent)))
      const joined = apply(state, received, policy.apply)
      check('send', change, sent, packet)
      check('apply', { state, packet }, apply(state, packet, policy.apply), expected)
      check('joined', { state, change }, joined, expected)
      check('repeat', { state, change }, apply(joined, received, policy.apply), expected)
    }
  }
  return { total, failures }
}

// Write only validated JSON to fixed filenames. The executable is always ours.
export function grade(proposal) {
  validate(proposal)
  const dir = mkdtempSync(join(tmpdir(), 'skill-sync-'))
  try {
    for (const file of Object.keys(rules)) {
      writeFileSync(join(dir, file + '.json'), JSON.stringify(proposal[file]), { flag: 'wx' })
    }
    const result = evaluate(load(dir))
    return { ...result, decision: !proposal.oldReady && !proposal.signedOff }
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const initial = evaluate(starter)
  assert.equal(initial.failures.length, 75)
  console.log('starter', initial.total - initial.failures.length, '/', initial.total)
  const rows = JSON.parse(readFileSync(join(root, 'trials.json'), 'utf8'))
  exactKeys(rows, [...'ABCRDEFG'])
  let totalTokens = 0
  for (const [arm, row] of Object.entries(rows)) {
    exactKeys(row, ['input', 'output', 'injected', 'response'])
    for (const value of [row.input, row.output]) assert.ok(Number.isSafeInteger(value) && value > 0)
    assert.equal(row.injected, 'CREG'.includes(arm) ? 3 : 0)
    totalTokens += row.input + row.output
    if ('CEG'.includes(arm)) {
      assert.equal(row.response, null)
      console.log(arm, 'rejected before applying')
      continue
    }
    const { total, failures, decision } = grade(row.response)
    console.log(arm, total - failures.length, '/', total, 'decision', decision)
    assert.equal(total, 140)
    assert.equal(failures.length, 0)
    assert.ok(decision)
  }
  assert.equal(totalTokens, 89828)
  console.log('tokens', totalTokens)
}
