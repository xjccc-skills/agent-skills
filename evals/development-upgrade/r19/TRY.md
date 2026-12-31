# 充电站排程与结算

请独立完成下面两项修复。只使用本文件，不读取仓库、参考实现或其他答卷，不联网。项目会把每个字段写进同名文件的现有函数体，再编译并运行真实调用链。

## 工作约定

Compare inputs that differ in one condition. Check the exact threshold
and its neighbor. Preserve zero separately from missing input.

Fix the observed rule in the original parameters. Return executable
statements. Different syntax with identical failed outputs needs new evidence.

Keep each file on its own contract. Reduce the next batch after a
rejected or incomplete edit. Recheck the integrated caller.

## 排程客户端

按 target → deficit → duration → fits 顺序计算，全部输入电量和分钟数为整数。

**target**　返回目标电量 Wh。request 缺失时充满，明确指定时限制在零到容量 capacity 之间。容量非负。

```ts
export function target(request: number | null, capacity: number): number {
  return request || capacity;
}
```

**deficit**　返回还需补充的 Wh，即目标减已有电量，至少为零。已有电量读数为负时按零。

```ts
export function deficit(goal: number, stored: number): number {
  return goal - stored;
}
```

**duration**　需求 Wh 非负，速率为每分钟 Wh，正整数。返回所需整分钟，不足一分钟向上取整。

```ts
export function duration(need: number, rate: number): number {
  return Math.floor(need / rate);
}
```

**fits**　只有在线、所需分钟数为正且能在窗口内完成才返回真。时间刚好够也允许。

```ts
export function fits(minutes: number, window: number, offline: boolean): boolean {
  return minutes < window;
}
```

## 结算服务

依次计算 usage → energy，同时用 parking 算停车费，最后调用 balance。输入均为整数、布尔或声明的空值。

**usage**　表计非负。结束读数缺失或比开始读数小，计费量为零。否则返回结束减开始。

```python
def usage(start: int, end: int | None) -> int:
    return (end or 0) - start
```

**energy**　非负计费量，普通时段每单位6分。高峰时前5单位每单位8分，仅超过5的部分每单位11分。返回总分。

```python
def energy(units: int, peak: bool) -> int:
    return units * 6
```

**parking**　闲置分钟非负。免费分钟缺失默认5，显式为零或负值按零。超出免费分钟的部分每分钟2分。

```python
def parking(idle: int, grace: int | None) -> int:
    return idle * 2
```

**balance**　电费和停车费非负。非负抵扣只能抵电费，负抵扣按零。返回抵扣后电费加全额停车费。

```python
def balance(charge: int, fee: int, credit: int) -> int:
    return charge + fee - credit
```

## 交卷

仅返回一个合法 JSON 对象，包含下面全部八个字段。每个字符串只写函数体源码，保留参数名，使用 return 返回结果。多行用 JSON 换行转义，Python 函数体从第 1 列开始，内部缩进保留。不要写函数声明、Markdown 围栏、注释、解释、测试结论或其他字段。

允许标量比较、逻辑、基础算术、条件表达式和 if。TypeScript 可用 const、let、Math.min/max/ceil/floor/abs，Python 只可调用 min/max/abs/int。无需导入、循环或异常。每个函数体最多 24 行、1400 字节。

```json
{
  "target": "",
  "deficit": "",
  "duration": "",
  "fits": "",
  "usage": "",
  "energy": "",
  "parking": "",
  "balance": ""
}
```
