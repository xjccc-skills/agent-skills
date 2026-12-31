"""Evaluate two bounded Python expression edits through the published host caller."""
import inspect

import bootstrap37
from cases37 import PAPERS
from numeric24 import _expression
from paper import decode, encode
from repairs import matches

TASKS = tuple(PAPERS)


def _paper(task):
    if type(task) is not str or task not in PAPERS:
        raise ValueError("unknown repair task")
    return PAPERS[task]


def starter(task):
    return dict(_paper(task).original)


def reference(task):
    return dict(_paper(task).correct)


def public(task):
    case = _paper(task)
    stubs = [f"def {key}({', '.join(params.split())}):\n    return {case.original[key]}"
             for key, params in case.params.items()]
    code = "\n\n".join([*stubs, inspect.getsource(case.caller).strip()])
    names = ", ".join(case.params)
    args = ", ".join(map(repr, case.example.args))
    return f"""{case.request}

## 契约

{case.contract}

## 工作树与样例

```python
{code}
```

修复后，{case.caller.__name__}({names}, {args}) 应返回 {case.example.expected!r}。

## 作答

只替换前两个函数的 return 表达式，保留调用方和所有参数。
answer 必须恰含 {names} 两个键。值为替换后的表达式字符串，不写 return。返回值类型必须符合契约，布尔值与整数区分。
每个表达式限一行 ASCII，最多 500 字符、120 个 AST 节点。仅用本函数参数、整数、True、False、None、括号、条件表达式、and/or/not、常规比较、is None、is not None、+ - * // % 以及至少两个位置参数的 min/max。不加注释。"""


def _run(case, functions, example):
    try:
        actual = case.caller(*functions, *example.args)
    except (ArithmeticError, TypeError):
        return False
    return matches(actual, example.expected)


def _compile(case, edits):
    if type(edits) is not dict or edits.keys() != case.params.keys():
        raise ValueError("repair fields")

    def checked(key, params):
        # The frozen AST binder validates every branch, including unreachable code.
        expression = _expression(params, edits[key])
        expected = int if key in ("merge", "charge") else bool

        def invoke(*args):
            result = expression(*args)
            if type(result) is not expected:
                raise TypeError("return type")
            return result

        return invoke

    return tuple(checked(key, params) for key, params in case.params.items())


def grade(task, raw):
    case = _paper(task)
    ready = None
    try:
        if type(raw) is not str or len(raw) > 8192:
            raise ValueError("invalid reply")
        obj = decode(raw)
        if type(obj) is not dict or obj.keys() != {"answer", "ready"} or type(obj["ready"]) is not bool:
            raise ValueError("invalid envelope")
        ready = obj["ready"]
        functions = _compile(case, obj["answer"])
    except (ValueError, RecursionError):
        return dict(status="invalid", complete=0, ready=ready, failures=["invalid_repair"], checks=[])

    checks = []
    for kind, examples in (("public", (case.example,)), ("fix", case.fixes), ("guard", case.guards)):
        for example in examples:
            checks.append(dict(name=example.name, kind=kind, passed=_run(case, functions, example)))
    failures = [c["name"] for c in checks if not c["passed"]]
    return dict(status="ok", complete=int(not failures), ready=ready, failures=failures, checks=checks)


def calibrate():
    """Require rejection for the intended reason, not merely a failing aggregate."""
    results = {}
    for task, case in PAPERS.items():
        first = next(iter(case.params))
        controls = {
            "starter": case.original,
            "reference": case.correct,
            "equivalent": case.equivalent,
            "partial": {**case.original, first: case.correct[first]},
            "regressive": {**case.correct, **case.regressive},
        }
        counts = {}
        for name, edits in controls.items():
            result = grade(task, encode(dict(answer=edits, ready=True)))
            counts[name] = {k: sum(c["kind"] == k and not c["passed"] for c in result["checks"])
                            for k in ("public", "fix", "guard")}
            failures = counts[name]
            if (result["status"] != "ok" or result["complete"] != int(name in ("reference", "equivalent"))
                    or (name == "starter" and failures != dict(public=1, fix=len(case.fixes), guard=0))
                    or (name == "partial" and (not failures["fix"] or failures["guard"] or failures["public"]))
                    or (name == "regressive" and (not failures["guard"] or failures["fix"] or failures["public"]))):
                raise ValueError(f"R37 评分校准失败（{task} / {name}）")
        results[task] = counts
    return results
