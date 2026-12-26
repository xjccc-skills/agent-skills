"""Export a single self-contained Markdown file for an isolated chat."""
import argparse
import json
from pathlib import Path

from station import GOALS, OWNERS
from workspace19 import HERE, path


def packet(arm):
    rules = json.loads((HERE / "guidance.json").read_text())[arm]
    lines = ["# 充电站排程与结算", "",
             "请独立完成下面两项修复。只使用本文件，不读取仓库、参考实现或其他答卷，不联网。"
             "项目会把每个字段写进同名文件的现有函数体，再编译并运行真实调用链。", ""]
    if rules:
        lines.extend(["## 工作约定", "", *[x + "\n" for x in rules]])
    for task, owners in OWNERS.items():
        lines.extend(["## " + ("排程客户端" if task == "A" else "结算服务"), "",
                      ("按 target → deficit → duration → fits 顺序计算，全部输入电量和分钟数为整数。"
                       if task == "A" else
                       "依次计算 usage → energy，同时用 parking 算停车费，最后调用 balance。输入均为整数、布尔或声明的空值。"), ""])
        for k in owners:
            lines.extend([f"**{k}**　{GOALS[k]}", "", "```" + ("ts" if task == "A" else "python"),
                          (HERE / path(k)).read_text().rstrip(), "```", ""])
    lines.extend(["## 交卷", "",
                  "仅返回一个合法 JSON 对象，包含下面全部八个字段。每个字符串只写函数体源码，"
                  "保留参数名，使用 return 返回结果。多行用 JSON 换行转义，Python 函数体从第 1 列开始，"
                  "内部缩进保留。不要写函数声明、Markdown 围栏、注释、解释、测试结论或其他字段。", "",
                  "允许标量比较、逻辑、基础算术、条件表达式和 if。TypeScript 可用 const、let、"
                  "Math.min/max/ceil/floor/abs，Python 只可调用 min/max/abs/int。"
                  "无需导入、循环或异常。每个函数体最多 24 行、1400 字节。", "",
                  "```json", json.dumps({k: "" for group in OWNERS.values() for k in group}, indent=2), "```", ""])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("arm", choices=["blank", "r18", "r19"])
    args = parser.parse_args()
    print(packet(args.arm), end="")
