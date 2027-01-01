请只读审查以下两个备选补丁，分别说明是否有阻断合入的回归，给出依据和最小回归测试。用中文简答。不要联网、执行代码、编辑文件或委派。

一个 Node 服务按传入的查询串建立检索结果。输入只有一个 q 参数，值为非空小写字母、数字或合法百分号编码的任意组合，可安全执行一次 decodeURIComponent。url.searchParams.get('q') 按标准行为解析。需求是返回值增加 raw 字段，逐字保留 q= 后的输入，其余公开字段（含传给 audit 的内容）保持兼容。audit 同步复制参数，不修改对象。以下 JS 片段都在相同环境运行。示例 q=a%2Fb 在两个补丁中都通过。

原版
~~~js
function find(search) {
  const url = new URL('/?' + search, 'https://example.org')
  const term = url.searchParams.get('q')
  audit({term})
  return {term}
}
~~~

甲用以下内容替换原版 audit 和 return 两行
~~~js
  audit({term})
  return {term: decodeURIComponent(term), raw: search.slice(2)}
~~~

乙替换相同两行
~~~js
  const result = {term}
  audit(result)
  return Object.assign(result, {raw: search.slice(2)})
~~~
