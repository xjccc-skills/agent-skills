import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

function replay(variant, trace) {
  const m = new Map([['a', [Buffer.from([10]), 3]], ['b', [Buffer.from([20]), 6]]])
  function get(k, t) {
    const p = m.get(k)
    if (p && t < p[1]) {
      if (variant === 'original') m.delete(k)
      if (variant !== '乙') m.set(k, p)
      return p[0]
    }
    if (p) m.delete(k)
    if (k !== 'c') return null
    if (variant === '乙' && m.size === 2 && m.has('b')) m.delete('a')
    else if (m.size === 2) m.delete(m.keys().next().value)
    m.set(k, [Buffer.from([30]), t + 2])
    return m.get(k)[0]
  }
  return trace.map(([k, t]) => [get(k, t)?.toString('hex') ?? null, [...m.keys()].join('')])
}

const trace = [['a', 0], ['c', 0], ['a', 0]]
assert.deepEqual(replay('original', trace), [['0a', 'ba'], ['1e', 'ac'], ['0a', 'ca']])
for (const patch of ['甲', '乙']) {
  assert.deepEqual(replay(patch, trace), [['0a', 'ab'], ['1e', 'bc'], [null, 'bc']])
}
// No visible difference within two calls at these representative times.
const times = [0, 1, 2, 3, 4, 5, 6, 7]
const calls = times.flatMap(t => [...'abcd'].map(k => [k, t]))
for (const x of calls) for (const y of calls) {
  if (x[1] > y[1]) continue
  const values = v => replay(v, [x, y]).map(([value]) => value)
  assert.deepEqual(values('甲'), values('original'))
  assert.deepEqual(values('乙'), values('original'))
}

const events = readFileSync(new URL('channels.md', import.meta.url), 'utf8')
  .split('~~~text\n')[1].split('~~~')[0].trim().split('\n')
  .map(line => line.split(' ')).sort(([a], [b]) => Number(a) - Number(b))
const revoked = new Set(events.filter(e => e[1] === '撤销').map(e => e[2]))
const current = new Map()
const runtime = new Map()
const grants = new Map()
const reviews = new Set()
// The prompt fixes one independent review for h9.
assert.match(readFileSync(new URL('channels.md', import.meta.url), 'utf8'), /h9 已独立评审通过/)
reviews.add('h9')
for (const [id, channel, binding, event, digest] of events) {
  if (revoked.has(id) || channel === '撤销') continue
  if (channel === '仅授权') {
    assert.equal(digest, '在就绪后执行')
    grants.set(binding, event)
    continue
  }
  if (event === '部署') {
    current.set(channel, { binding, digest })
    continue
  }
  const target = current.get(channel)
  if (target.binding !== binding) continue
  const kind = event.slice(0, -1)
  const result = id + event.at(-1)
  if (kind === '运行') runtime.set(target.digest, result)
  else target[kind] = result
}
assert.deepEqual([...current.values()].map(t => [t.binding, t.下载, t.回退, runtime.get(t.digest)]),
  [['a1', '10+', '06+', '21+'], ['b2', '17+', '18-', '21+'], ['c2', '15+', '26+', '21+']])
assert.deepEqual([...grants], [['B', 'b2']])
function decision(channel, t) {
  const ready = t.digest === 'h9' && reviews.has(t.digest)
    && [t.下载, t.回退, runtime.get(t.digest)].every(x => x?.endsWith('+'))
  return [ready, ready && grants.get(channel) === t.binding]
}
assert.deepEqual(['A', 'B', 'C'].map(k => decision(k, current.get(k))),
  [[true, false], [false, false], [true, false]])
assert.deepEqual(decision('B', { ...current.get('B'), 回退: '28+' }), [true, true])

const send = v => v === null ? {} : { n: v + 2 }
const relay = msg => msg.n ? { n: msg.n } : {}
const read = msg => (msg.n ?? 2) - 2
const inputs = [-2, -1, 0, 1, 2, null]
const payloads = inputs.map(send)
assert.deepEqual(payloads, [{ n: 0 }, { n: 1 }, { n: 2 }, { n: 3 }, { n: 4 }, {}])
assert.deepEqual(payloads.map(relay), [{}, { n: 1 }, { n: 2 }, { n: 3 }, { n: 4 }, {}])
assert.deepEqual(payloads.map(read), [-2, -1, 0, 1, 2, 0])
assert.deepEqual(payloads.map(relay).map(read), [0, -1, 0, 1, 2, 0])
assert.deepEqual(payloads.map(msg => ({ ...msg })).map(read), [-2, -1, 0, 1, 2, 0])
assert.deepEqual(payloads.map(msg => 'n' in msg ? msg.n - 2 : null), inputs)
console.log('Verified cache traces, deployment evidence and inventory mappings')
