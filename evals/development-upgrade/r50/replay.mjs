// Independent checks of the examples in review.md, handoff.md and transfer.md.
// No model output is executed.
import assert from 'node:assert/strict'

function allowed(q) {
  if (!/^(?:[a-z0-9]|%[0-9a-fA-F]{2})+$/.test(q)) return false
  try {
    decodeURIComponent(q)
    return true
  } catch {
    return false
  }
}

function observe(q, variant) {
  assert(allowed(q))
  const search = 'q=' + q
  const term = new URL('/?' + search, 'https://example.org').searchParams.get('q')
  const result = { term }
  const snapshot = { ...result }
  if (variant === 'base') return [result, snapshot]
  if (variant === '甲') return [{ term: decodeURIComponent(term), raw: search.slice(2) }, snapshot]
  assert.equal(variant, '乙')
  return [Object.assign(result, { raw: search.slice(2) }), snapshot]
}

assert.equal(allowed('%252F'), false)
assert.equal(allowed('%FF'), false)
for (const [q, term] of [['a%2Fb', 'a/b'], ['%252f', '%2f'], ['%25', '%']]) {
  assert.deepEqual(observe(q, 'base'), [{ term }, { term }])
  assert.deepEqual(observe(q, '乙'), [{ term, raw: q }, { term }])
}
assert.deepEqual(observe('a%2Fb', '甲'), observe('a%2Fb', '乙'))
assert.deepEqual(observe('%252f', '甲'), [{ term: '/', raw: '%252f' }, { term: '%2f' }])
assert.throws(() => observe('%25', '甲'), URIError)

const pack = ms => ({ seconds: ms })
const unpack = x => x.seconds
assert.deepEqual(pack(3000), { seconds: 3000 })
assert.equal(unpack({ seconds: 3 }), 3)
assert.equal(unpack(pack(3000)), 3000)
console.log('Verified review and handoff examples')

function repeatSave(variant) {
  const items = [{ id: 'a', priority: 1 }, { id: 'b', priority: 2 }]
  const snapshots = []
  function save(items) {
    snapshots.push(structuredClone(items))
    const display = (variant === 'P' ? items : [...items]).sort((a, b) => b.priority - a.priority)
    return { first: items[0].id, display }
  }
  const result = save(items)
  save(items)
  return [result.first, result.display[0].id, items[0].id, snapshots.map(s => s[0].id)]
}
assert.deepEqual(repeatSave('P'), ['b', 'b', 'b', ['a', 'b']])
assert.deepEqual(repeatSave('Q'), ['a', 'b', 'a', ['a', 'a']])
console.log('Verified transfer examples')
