# 波形选区的两个适配器

波形窗口是整数半开区间 [left,right)，选区也为半开区间 [a,b)，允许 a=b。窗口非空。导出模块向外部工具传递选区片段，显示模块也要接收外部生成的标准消息。以下为两个旧模块。

```python
def export(left, right, a, b):
    if a < left or b > right or a >= b:
        return None
    return (a-left+1, b-a-1)

def render(left, packet):
    if packet is None:
        return None
    x, w = packet
    return (left+x-1, left+x+w)
```

窗口 [10,16)，选区 [11,15)。before 填旧版先导出再显示得到的 [起点, 终点]。evidence 填四个整数，前两项为旧导出器的实际消息，后两项为仅向旧显示模块注入标准消息 (1,4) 后得到的两个端点。

新标准要求先取选区与窗口的交集。非空则传输 (相对窗口左端的零基偏移, 覆盖采样点数)，显示端恢复原坐标系的两个半开端点。交集为空则传 None 并显示 None。选区可跨越任意窗口边界。

- crop 选 fit 沿用旧版拒绝条件，intersect 计算 lo=max(a,left)、hi=min(b,right) 且 hi≤lo 时拒绝，clamp 同样计算交集但仅 hi<lo 时拒绝。fit 通过时 lo=a、hi=b。
- start 选 local 为 lo-left，one 为 lo-left+1，global 为 lo。
- width 选 span 为 hi-lo，gap 为 hi-lo-1，upper 为 hi-left。
- end 为非空消息 (x,w) 的显示方式。令 p=left+x，sum 返回 (p,p+w)，both 返回 (p-1,p+w)，point 返回 (p,left+w)。

```json
{"answer":{"before":[],"evidence":[],"crop":"","start":"","width":"","end":""},"ready":false}
```
