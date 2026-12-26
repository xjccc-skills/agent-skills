const test = require('node:test')
const assert = require('node:assert/strict')
const {calc, compare, rate} = require('./metrics.js')

const input = {
  model: 'demo', round: 1, rmode: '纯文本', rtask: 'Q4', rarm: 'R2',
  state: '完整', score: '11111', veto: '无', tin: 90, tout: 10, cache: 40,
  seconds: 12, fixes: 0, more: null, moresec: null
}

test('five-bit grading, mandatory checks and risk counts', () => {
  const cases = [
    ['K2', [1, 2, 4], [2]], ['M7', [1, 2, 3, 4], [1, 2, 3]],
    ['R6', [1, 2, 5], [2, 3]], ['Q4', [1, 2, 3, 4], [2, 3, 4]],
    ['T9', [2, 3, 4], [2, 3, 4]]
  ]
  for (const [rtask, must, risks] of cases) {
    for (let n = 0; n < 32; n++) {
      const score = n.toString(2).padStart(5, '0')
      const result = calc({...input, rtask, score})
      const points = score.split('1').length - 1
      assert.equal(result.points, points)
      assert.equal(result.miss, risks.filter(i => score[i - 1] === '0').length)
      assert.equal(result.passed, points >= 4 && must.every(i => score[i - 1] === '1') ? '是' : '否')
    }
  }
  assert.equal(calc({...input, veto: '有'}).passed, '否')
  assert.equal(calc({...input, score: ''}).miss, null)
})

test('missing receipts stay unknown, including follow-up costs', () => {
  assert.equal(calc({...input, tin: null}).tokens, null)
  assert.equal(calc({...input, cache: null}).unc, null)
  assert.equal(calc({...input, fixes: null}).all, null)
  assert.equal(calc({...input, fixes: 1}).time, null)
  assert.equal(rate(0, 0), null)
  assert.equal(rate(0, 5), '-100.0%')
})

test('only matched complete records contribute to a paired change', () => {
  const r3 = calc({...input, rarm: 'R3', tin: 65, fixes: 1, more: 30, moresec: 4})
  const pair = changes => compare([calc({...input, ...changes}), r3], 'R2')
  assert.deepEqual(pair({})[0].slice(6), [0, -25, '-25.0%', -25, 0, '0.0%', 0, 1, 5, 4])
  for (const change of [{model: 'other'}, {round: 2}, {state: '中断'}, {score: ''},
                        {rarm: '空白'}, {rtask: 'K2'}, {rmode: '离线项目'}]) {
    assert.deepEqual(pair(change), [])
  }
})
