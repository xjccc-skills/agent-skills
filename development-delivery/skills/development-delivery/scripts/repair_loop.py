"""Trusted host helpers for bounded regression generation and enforced retests."""
from copy import deepcopy
from itertools import product
from math import prod

import evidence_gate as gate


def examples(axes, *, incidents=(), limit=64, independent=False):
    """Cross small project-defined boundary domains and retain exact past inputs."""
    gate.require(gate.mapping(axes) and axes and type(limit) is int and limit > 0,
                 "expected named domains and a positive case budget")
    gate.require(all(isinstance(values, list) and values for values in axes.values()),
                 "empty or invalid boundary domain")
    gate.require(type(independent) is bool, "expected a boolean independence decision")
    if independent:
        # The first value in each domain defines the common control.
        count = 1 + sum(len(values) - 1 for values in axes.values())
    else:
        count = prod(map(len, axes.values()))
    gate.require(count <= limit, "boundary cases exceed budget")
    unique = {}
    for sample in incidents:
        gate.require(gate.mapping(sample) and sample.keys() == axes.keys(), "incident fields differ")
        unique[gate.canonical(sample)] = sample
        gate.require(len(unique) <= limit, "incident budget exceeded")
    if independent:
        control = {name: values[0] for name, values in axes.items()}
        unique[gate.canonical(control)] = control
        for name, values in axes.items():
            for value in values[1:]:
                sample = {**control, name: value}
                unique[gate.canonical(sample)] = sample
    else:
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


def focus(plan, defects):
    """One counterexample per target, with a nearby contrasting failure when available."""
    grouped = {}
    for key, error in defects.items():
        grouped.setdefault(plan[key]["target"], []).append(error)
    result = {}
    for target, errors in grouped.items():
        first = errors[0]
        result[target] = [first]
        a = first["input"]
        if not gate.mapping(a):
            continue
        for other in errors[1:]:
            b = other["input"]
            if (gate.mapping(b) and a.keys() == b.keys()
                    and sum(gate.canonical(a[k]) != gate.canonical(b[k]) for k in a) == 1
                    and gate.canonical(first["expected"]) != gate.canonical(other["expected"])):
                result[target].append(other)
                break
    return deepcopy(result)


def same_results(before, after):
    """Compare typed outcomes keyed by check ID. Omit trace IDs and file hashes."""
    gate.require(gate.mapping(before) and before and gate.mapping(after) and before.keys() == after.keys(),
                 "expected identical nonempty sets of check IDs")
    return gate.canonical(before) == gate.canonical(after)


def repeated_attempt(before, after, *, previous_rejections, rejections):
    """An identical rollback can coexist with a cosmetic edit by another writer."""
    for errors in (previous_rejections, rejections):
        gate.require(gate.mapping(errors) and all(map(gate.label, errors.values())),
                     "expected rejection reasons keyed by writer")
    return same_results(before, after) and previous_rejections == rejections


def run(root, plan, observe, repair, *, retries=1, claims=None, previous=None,
        stop_unchanged=False, stop_equivalent=False):
    """A repair callback may edit the candidate. Only new observations can clear failures."""
    gate.require(type(retries) is int and retries >= 0, "invalid retry budget")
    gate.require(type(stop_unchanged) is bool, "expected a boolean retry policy")
    gate.require(type(stop_equivalent) is bool, "expected a boolean outcome policy")
    prior_results = None
    plan = deepcopy(plan)
    last = None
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
        if stop_equivalent:
            results = {k: [state.split()[0], entry["receipts"].get(k, {}).get("observed")]
                       for k, state in previous["checks"].items()}
            if prior_results is not None and same_results(prior_results, results):
                return dict(ready=False, history=history, stopped="equivalent")
            prior_results = results
        if stop_unchanged:
            files = {name for spec in plan.values() for name in spec["files"]}
            signature = gate.digest([{name: gate.file_id(root.resolve(), name) for name in files},
                                     entry["failures"]])
            if last == signature:
                return dict(ready=False, history=history, stopped="unchanged")
            last = signature
        repair(deepcopy(defects))
    return dict(ready=previous["ready"], history=history)


def contrasts(plan, defects, *, fields):
    """Pair an observed defect with a different requirement across one decision input.

    Fields are ordered by project priority. A reference is an expectation only.
    Match target, config, dependencies and all other inputs, preserving JSON types.
    """
    gate.require(isinstance(fields, (tuple, list)) and all(map(gate.label, fields))
                 and len(set(fields)) == len(fields), "expected ordered distinct field names")
    gate.require(gate.mapping(defects) and defects.keys() <= plan.keys(), "unknown defect")
    result = {}
    for field in fields:
        groups = {}
        for key, rule in plan.items():
            sample = rule["input"]
            if rule["target"] in result or not gate.mapping(sample) or field not in sample:
                continue
            fixed = {k: v for k, v in sample.items() if k != field}
            group = gate.canonical([rule["target"], rule["config"], sorted(rule["files"]), fixed])
            groups.setdefault(group, []).append(key)
        for keys in groups.values():
            target = plan[keys[0]]["target"]
            if target in result:
                continue
            failed = next((k for k in keys if k in defects), None)
            if failed is None:
                continue
            anchor = plan[failed]
            for key in keys:
                other = plan[key]
                if (gate.canonical(other["input"][field]) != gate.canonical(anchor["input"][field])
                        and gate.canonical(other["expected"]) != gate.canonical(anchor["expected"])):
                    result[target] = dict(field=field, failed=failed, reference=key)
                    break
    return result
