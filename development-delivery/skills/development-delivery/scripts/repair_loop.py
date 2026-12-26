"""Trusted host helpers for bounded regression generation and enforced retests."""
from copy import deepcopy
from itertools import product
from math import prod

import evidence_gate as gate


def examples(axes, *, incidents=(), limit=64):
    """Cross small project-defined boundary domains and retain exact past inputs."""
    gate.require(gate.mapping(axes) and axes and type(limit) is int and limit > 0,
                 "expected named domains and a positive case budget")
    gate.require(all(isinstance(values, list) and values for values in axes.values()),
                 "empty or invalid boundary domain")
    gate.require(prod(map(len, axes.values())) <= limit, "boundary product exceeds budget")
    unique = {}
    for sample in incidents:
        gate.require(gate.mapping(sample) and sample.keys() == axes.keys(), "incident fields differ")
        unique[gate.canonical(sample)] = sample
        gate.require(len(unique) <= limit, "incident budget exceeded")
    for values in product(*axes.values()):
        sample = dict(zip(axes, values))
        unique[gate.canonical(sample)] = sample
    gate.require(len(unique) <= limit, "combined case budget exceeded")
    return deepcopy(list(unique.values()))


def attempt(root, plan, observe, previous=None, claims=None):
    """Run every observation on a stable candidate. None means no receipt."""
    bindings = gate.snapshot(plan, root, previous)
    receipts = {}
    for key, spec in plan.items():
        observation = observe(key, deepcopy(spec["input"]))
        if observation is None:
            continue
        status, actual, ref = observation
        receipts[key] = dict(scope=bindings[key]["scope"], status=status,
                             observed=deepcopy(actual), ref=ref)
    report = gate.verify(plan, receipts, root, previous, claims)
    failures = {}
    for key in report["pending"]:
        failures[key] = dict(state=report["checks"][key], input=plan[key]["input"],
                             expected=plan[key]["expected"], actual=receipts.get(key, {}).get("observed"))
    return dict(report=report, receipts=receipts, failures=failures)


def run(root, plan, observe, repair, *, retries=1, claims=None, previous=None):
    """A repair callback may edit the candidate. Only new observations can clear failures."""
    gate.require(type(retries) is int and retries >= 0, "invalid retry budget")
    plan = deepcopy(plan)
    history = []
    for index in range(retries + 1):
        reported = claims() if claims is not None else None
        if claims is not None:
            gate.require(gate.mapping(reported), "expected current claims")
        entry = attempt(root, plan, observe, previous, reported)
        history.append(entry)
        previous = entry["report"]
        if previous["ready"] or index == retries:
            break
        # Missing or outdated proof requires new evidence, not speculative code changes.
        defects = {k: v for k, v in entry["failures"].items()
                   if v["state"].split()[0] in ("fail", "mismatch")}
        if not defects:
            break
        repair(deepcopy(defects))
    return dict(ready=previous["ready"], history=history)
