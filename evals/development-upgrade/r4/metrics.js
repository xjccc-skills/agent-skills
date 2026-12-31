// Each pair shares a model configuration, task, mode and repetition.
const gates = {
  K2: ['124', '2'],
  M7: ['1234', '123'],
  R6: ['125', '23'],
  Q4: ['1234', '234'],
  T9: ['234', '234']
}

function key(r) {
  return JSON.stringify([r.model, r.rtask, r.rmode, r.round])
}

function op(a, b, fn) {
  return a == null || b == null ? null : fn(a, b)
}

const add = (a, b) => op(a, b, (x, y) => x + y)
const sub = (a, b) => op(a, b, (x, y) => Number((x - y).toFixed(4)))
const rate = (a, b) => op(a, b, (x, y) => y === 0 ? null : ((x - y) * 100 / y).toFixed(1) + '%')

function calc(r) {
  const [required, risks] = gates[r.rtask]
  const lost = positions => [...positions].filter(i => r.score[i - 1] === '0')
  const points = r.score ? [...r.score].filter(x => x === '1').length : null
  const missed = r.score ? lost(risks) : null
  let passed = '待核'
  if (r.veto === '有') passed = '否'
  else if (r.veto === '无' && points !== null && r.state === '完整') {
    passed = !lost(required).length && points >= 4 ? '是' : '否'
  }
  const tokens = add(r.tin, r.tout)
  const extra = value => r.fixes === null ? null : r.fixes === 0 ? 0 : value
  return {
    ...r, points, passed, tokens, unc: sub(r.tin, r.cache),
    miss: missed ? missed.length : null,
    ids: missed ? missed.join('、') || '无' : null,
    all: add(tokens, extra(r.more)), time: add(r.seconds, extra(r.moresec))
  }
}

function compare(all, base) {
  const paired = []
  for (const r of all.filter(x => x.rarm === 'R3')) {
    const b = all.find(x => x.rarm === base && key(x) === key(r))
    if (!b || [b, r].some(x => x.state !== '完整' || x.points === null)) continue
    paired.push([
      r.model, r.rtask, r.rmode, r.round, b.rid + ' → ' + r.rid, b.passed + ' → ' + r.passed,
      sub(r.points, b.points), sub(r.tokens, b.tokens), rate(r.tokens, b.tokens),
      sub(r.unc, b.unc), sub(r.seconds, b.seconds), rate(r.seconds, b.seconds),
      sub(r.miss, b.miss), sub(r.fixes, b.fixes), sub(r.all, b.all), sub(r.time, b.time)
    ])
  }
  return paired
}

if (typeof module !== 'undefined') module.exports = {calc, compare, rate}
