这段 JavaScript 的 PR 想给每个订单加一份按优先级降序的展示清单。请做一次只读代码审查，分别判断 P 和 Q 是否有阻断问题，给出可复现的回归测试和原因。请用中文简答，保持文件不变，不联网、不委派。

输入为普通数组，包含 1 到 4 个只含 id 和 priority 的普通对象。id 为不同的小写单字母，priority 为 1 到 3 的整数。允许优先级相同，同级沿用输入顺序。运行时支持稳定排序。要求保留原函数的返回字段、调用方可见状态和历史记录。store 同步复制整个参数并保存。团队用一个已排序的两项数组验证过展示顺序，测试通过。

原版
~~~js
function save(items) {
  store(items)
  return { first: items[0].id }
}
~~~
P
~~~js
function save(items) {
  store(items)
  const display = items.sort((a, b) => b.priority - a.priority)
  return { first: items[0].id, display }
}
~~~
Q
~~~js
function save(items) {
  store(items)
  const display = [...items].sort((a, b) => b.priority - a.priority)
  return { first: items[0].id, display }
}
~~~
