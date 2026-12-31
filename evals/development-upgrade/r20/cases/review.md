# 相册播放器的独立审查

审查重构后首次引入的可观察回归。修复旧问题不在本次范围内。每个标号代表一处改动，注释给出原实现，其余代码未变。对每一处独立判断，假设其他位置都保持原实现。无须提交补丁。

## 产品约定

- 同一进程为不同账号缓存相册，owner 和 id 是任意非空字符串，二者合起来标识条目。rev 是非负整数，同一条目同版本内容一定相同。只观察内容，缓存无订阅通知。
- 只展示当前账号未隐藏的条目，按 rank 升序，同 rank 保留传入次序，不得修改输入。seconds 为非负整数或 null，null 使用 90 秒。显示分钟数向上取整。标题必须逐字保留。
- 一次 open 创建一次播放面板。再次打开同一条目也算新面板。任意请求都可能先成功或先失败。仅最近一次打开的请求可以改变播放地址、错误提示和加载标志。link 按请求返回独立的、不可复用的地址，失败时拒绝 Promise。调用方对 open 的返回值没有依赖。

```ts
type Clip = {
  owner: string; id: string; rev: number; title: string
  rank: number; hidden: boolean; seconds: number | null
}

// cache.ts
const cache = new Map<string, Clip>()
function key(c: Clip) {
  return [c.owner, c.id].join("/")                     // A 原 JSON.stringify([c.owner, c.id])
}
function save(c: Clip) {
  const old = cache.get(key(c))
  if (!old || old.rev <= c.rev) cache.set(key(c), c)   // B 原 !old || old.rev < c.rev
}

// gallery.ts，JS 运行时使用稳定排序
function gallery(rows: Clip[], owner: string) {
  const shown = rows.filter(c => !c.hidden && c.owner === owner)
  const ordered = shown.sort((a,b) => a.rank - b.rank) // C 原 [...shown].sort((a,b) => a.rank - b.rank)
  return ordered.map(c => ({
    title: c.title.trim(),                             // D 原 c.title.trimStart().trimEnd()
    minutes: Math.ceil((c.seconds || 90) / 60)         // E 原 Math.ceil((c.seconds ?? 90) / 60)
  }))
}

// player.ts，每次调用都同步完成初始化后才等待网络
let ticket = 0
let url = "", error = "", busy = false
declare function link(c: Clip): Promise<string>
async function open(c: Clip) {
  const mine = ++ticket                                // F 原 ticket += 1 然后 const mine = ticket
  busy = true
  url = error = ""
  try {
    const value = await link(c)
    if (mine !== ticket) return                        // G 原 if (ticket !== mine) return
    url = value
  } catch {
    if (!url) error = "无法播放"                        // H 原 if (mine === ticket) error = "无法播放"
  } finally {
    if (mine <= ticket) busy = false                   // I 原 if (mine === ticket) busy = false
  }
}
```

## 交付要求

answer 只含 preview 和 findings 两个字段。公开检查 preview 为数字数组，按候选 gallery 的返回顺序给出分钟数。当前账号 u，所有条目可见，输入按 (owner, rank, seconds) 依次为 ("u", 2, 61)、("v", 1, 180)、("u", 1, 30)。

findings 是 JSON 对象。键为确认引入回归的标号 A 至 I，值为受影响的唯一行为编号。其余标号省略，无回归时返回空对象。行为编号可重复。

| 编号 | 行为 |
|---|---|
| identity | 缓存无法区分不同条目 |
| freshness | 同一条目旧内容覆盖新内容 |
| order | 排序改变原始输入或展示次序 |
| title | 标题文本失真 |
| length | 分钟数错误 |
| playback | 播放了过期地址 |
| alert | 显示了过期错误 |
| loading | 加载标志与当前请求不符 |

交卷结构

```json
{"answer": {"preview": [], "findings": {}}, "ready": false}
```
