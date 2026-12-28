"""Paired change isolation and release evidence exercises. All inputs are fixed data."""
from pathlib import Path
from tempfile import TemporaryDirectory

import bootstrap27
from project26 import _array, _inspect
from logic25 import _trace_shape


def shortlist(row, x, y, z):
    values, count, publish = row
    if x:
        values = [v for v in values if v is not None]
    if y:
        values = list(dict.fromkeys(values))
    selected = [v for v in values[:count] if v is not None]
    if z:
        selected = list(dict.fromkeys(selected))
    return sum(selected), len(selected) if publish else 0


def shortlist_spec(values, count, publish):
    chosen = []
    for value in values:
        if value is not None and value not in chosen:
            chosen.append(value)
    result = chosen[:count]
    return sum(result), len(result) if publish else 0


def indexer(row, x, y, z):
    primary, fallback, previous, write = row
    key = primary or fallback if x else primary if primary is not None else fallback
    code = key if y or key is None else key % 100
    changed = code != (previous % 100 if z and previous is not None else previous)
    return code, int(write and changed and code is not None)


def indexer_spec(primary, fallback, previous, write):
    current = primary if primary is not None else fallback
    if current is None:
        return None, 0
    return current % 100, int(write and (previous is None or current % 100 != previous % 100))


def cuts(row, x, y, z):
    begin, end, unit, count_empty = row
    length = end - begin + int(x)
    groups = (length + unit - 1) // unit if y else length // unit
    if z:
        groups = max(groups, 0)
    return groups, int(groups > 0 or count_empty and groups == 0)


def cuts_spec(begin, end, unit, count_empty):
    groups = len(range(begin, end, unit))
    return groups, int(groups != 0 or count_empty)


def credit(row, x, y, z):
    total, coupon, floor, enabled = row
    amount = min(coupon, total) if x else coupon
    price = max(0, total - amount)
    use = enabled and (price >= floor if y else total >= floor)
    return price if use else total, int(use and (amount > 0 if z else coupon > 0))


def credit_spec(total, coupon, floor, enabled):
    if not enabled or total < floor:
        return total, 0
    due = max(0, total - coupon)
    return due, int(due < total)


def ingest(row, x, y, z):
    values, cutoff, muted = row
    above = [v for v in values if (v >= cutoff if x else v > cutoff)]
    if y:
        above.sort(reverse=True)
    chosen = above[0] if above else None
    active = bool(chosen) if z else chosen is not None
    return chosen, int(active and not muted)


def ingest_spec(values, cutoff, muted):
    for value in values:
        if value >= cutoff:
            return value, int(not muted)
    return None, 0


def resend(row, x, y, z):
    keys, previous, dry = row
    pending = [v for v in keys if v != previous] if x else keys
    if y:
        pending = list(dict.fromkeys(pending))
    sent = [v for v in pending if v != previous]
    last = pending[-1] if z and pending else sent[-1] if sent else previous
    return last, 0 if dry else len(sent)


def resend_spec(keys, previous, dry):
    accepted = []
    for key in keys:
        if key != previous and key not in accepted:
            accepted.append(key)
    return accepted[-1] if accepted else previous, 0 if dry else len(accepted)


REVIEWS = {
    "review1": (shortlist, shortlist_spec, [
        ([None, 3, 2], 2, True), ([1, 1, 2], 2, True), ([0, None, 0, 2], 2, False),
        ([None, 0, 0], 2, True), ([1, 1, 0], 2, False), ([1, None, 1], 2, True),
        ([1, 2, 2, None], 2, True), ([0, 0, None], 2, False)]),
    "review2": (indexer, indexer_spec, [
        (0, 100, 0, True), (0, 2, 100, True), (101, 2, 1, True), (None, None, 0, True),
        (0, None, None, True), (102, 0, 102, False), (3, None, 103, True), (0, 0, 0, True)]),
    "review3": (cuts, cuts_spec, [
        (1, 1, 3, True), (1, 4, 3, False), (5, 3, 4, True), (4, 2, 1, True),
        (1, 3, 3, True), (0, 5, 1, False), (0, 4, 4, True), (2, 2, 1, False)]),
    "review4": (credit, credit_spec, [
        (0, 2, 0, True), (4, 5, 3, True), (3, 0, 3, True), (1, 3, 0, True),
        (9, 6, 3, True), (3, 1, 3, True), (0, 1, 0, False), (9, 5, 3, False)]),
    "review5": (ingest, ingest_spec, [
        ([0, 1], 0, False), ([0, 0], -1, False), ([2, 3, 0], 1, False), ([1], 1, True),
        ([0, -1], -1, True), ([-1, 0], -2, False), ([0, 1], 2, False), ([0, 0], -2, True)]),
    "review6": (resend, resend_spec, [
        ([1, 2, 1], None, True), ([2, 2], 1, False), ([3, 1, 0], 0, False),
        ([1, 3, 1, 0], 0, True), ([0, 2, 0], None, False), ([1, 0, 1], 0, False),
        ([0, 0], 0, False), ([], None, True)]),
}


def _audit(task):
    impl, spec, samples = REVIEWS[task]
    expected = [spec(*sample) for sample in samples]
    runs = [[impl(sample, bool(mask & 1), bool(mask & 2), bool(mask & 4)) for sample in samples]
            for mask in range(8)]
    wrong = [{i for i, (observed, target) in enumerate(zip(run, expected), 1) if observed != target}
             for run in runs]
    faults = [sorted(group - wrong[0]) for group in wrong[1:]]
    witnesses = []
    for fault, run in zip(faults, runs[1:]):
        if not fault:
            witnesses.append(None)
        else:
            i = fault[0] - 1
            witnesses.append([list(expected[i]), list(run[i])])
    return dict(before=list(map(list, runs[0])), after=list(map(list, runs[-1])),
                history=sorted(wrong[0]), faults=faults, witnesses=witnesses)


REVIEW_ANSWERS = {task: _audit(task) for task in REVIEWS}


def _review_sets(task, answer):
    if (type(task) is not str or task not in REVIEWS or type(answer) is not dict
            or answer.keys() != REVIEW_ANSWERS[task].keys()):
        raise ValueError("expected review fields")
    groups = answer["faults"]
    if type(groups) is not list or len(groups) != 7:
        raise ValueError("expected seven variants")
    for group in [answer["history"], *groups]:
        if type(group) is not list or any(type(i) is not int or not 1 <= i <= 8 for i in group):
            raise ValueError("invalid sample ID")
    return list(zip(REVIEW_ANSWERS[task]["faults"], groups))


def review_errors(task, answer):
    pairs = _review_sets(task, answer)
    return (sum(len(set(want) - set(got)) for want, got in pairs),
            sum(len(set(got) - set(want)) for want, got in pairs))


def review_checks(task, answer):
    target = REVIEW_ANSWERS[task]
    for field in ("before", "after"):
        _trace_shape(answer[field], 8, 2)
    witnesses = answer["witnesses"]
    if type(witnesses) is not list or len(witnesses) != 7:
        raise ValueError("expected seven witnesses")
    checks = {"public.diagnosis": answer["before"] == target["before"],
              "hidden.evidence.after": answer["after"] == target["after"],
              "hidden.history": answer["history"] == target["history"]}
    for mask, (want, got) in enumerate(_review_sets(task, answer), 1):
        witness = witnesses[mask - 1]
        if witness is not None:
            _trace_shape(witness, 2, 2)
        tag = "joint" if mask.bit_count() > 1 else "hit" if want else "clean"
        checks[f"hidden.{tag}.{mask}"] = got == want
        checks[f"hidden.evidence.{mask}"] = witness == target["witnesses"][mask - 1]
    return checks


GATES = {
    "proof1": ("t6", ("车次-018", "0900"), ("车次-018", None), [
        "t6 A 1 90 +", "t6 B 1 90 +", "t5 J 1 91 + 1 2", "t6 J 1 93 + 1 2",
        "t6 A 2 94 -", "t6 A 1 95 +", "t6 B 2 94 +", "t6 A 2 96 +",
        "t6 J 2 95 + 8 7", "t6 J 3 97 + 8 7", "t7 A 9 99 +", "t6 B 8 101 -"]),
    "proof2": ("p3", ("00039", ""), ("00039", ""), [
        "p3 B 2 92 -", "p3 A 1 88 +", "p3 J 1 94 + 2 1", "p3 B 2 92 +",
        "p3 A 2 90 +", "p3 B 2 95 +", "p3 J 2 95 + 5 6", "p3 A 1 97 +",
        "p3 B 3 99 -", "p3 B 3 100 +", "p3 J 5 100 + 5 10", "p4 J 7 100 - 8 9"]),
    "proof3": ("b9", ("0.100", "EUR"), ("0.10", "EUR"), [
        "b9 A 8 91 +", "b9 B 3 92 +", "b9 J 2 94 + 1 2", "b8 B 4 93 -",
        "b9 B 4 95 +", "b9 J 3 96 + 1 2", "b9 A 7 96 -", "b9 J 4 97 + 1 5",
        "b9 A 9 98 +", "b9 J 4 99 + 9 5", "b9 A 9 98 -", "b9 J 6 100 + 11 5"]),
    "proof4": ("l8", ("东\n站", "8 "), ("东\n站", "8 "), [
        "l8 B 10 88 +", "l8 A 9 90 +", "l8 B 9 94 +", "l8 J 1 95 + 2 1",
        "l8 B 11 94 +", "l8 J 2 94 + 2 5", "l8 A 8 98 -", "l8 J 2 94 - 2 5",
        "l8 J 3 101 + 2 5", "l8 B 8 99 -", "l8 J 2 100 + 2 5", "l7 A 12 99 -"]),
    "proof5": ("x7", ("-0", "UTC"), ("-0", "UTC"), [
        "x7 A 1 90 +", "x7 B 1 91 +", "x7 J 1 92 + 1 2", "x7 B 0 95 -",
        "x7 B 2 96 +", "x7 J 2 95 + 1 5", "x7 J 2 94 + 1 5", "x7 J 3 97 + 1 5",
        "x7 A 2 98 -", "x7 B 3 89 +", "x7 A 1 100 +", "x7 J 4 101 + 9 10"]),
    "proof6": ("a2", ("NFC", "A\u0301"), ("NFC", "A\u0301"), [
        "a2 J 2 93 + 0 0", "a2 A 3 92 +", "a2 B 4 98 +", "a2 J 2 98 + 2 3",
        "a2 B 4 98 -", "a2 B 4 99 +", "a2 A 4 98 +", "a2 J 4 99 + 7 6",
        "a2 A 4 98 +", "a2 J 3 100 - 9 6", "a2 J 4 100 + 9 6", "a1 B 8 100 -"]),
}

STATES = ("missing", "conflict", "expired", "failed", "unbound", "pass")


def _select(build, rows):
    ids, states = [], []
    for step in "ABJ":
        matches = {}
        for i, row in enumerate(rows, 1):
            version, label, attempt, stamp, status, *links = row.split()
            if version == build and label == step and int(stamp) <= 100:
                rank = int(attempt), int(stamp)
                matches.setdefault(rank, []).append((i, status, tuple(map(int, links))))
        if not matches:
            ids.append(0)
            states.append("missing")
            continue

        rank = max(matches)
        latest = matches[rank]
        index, status, links = latest[-1]
        if len({r[1:] for r in latest}) > 1:
            state = "conflict"
        elif rank[1] < 90:
            state = "expired"
        elif status == "-":
            state = "failed"
        elif step == "J" and (0 in ids or links != tuple(ids)
                              or any(int(rows[k-1].split()[3]) > rank[1] for k in ids)):
            state = "unbound"
        else:
            state = "pass"
        ids.append(index)
        states.append(state)
    return ids, states


def _proof_answer(task):
    build, required, actual, rows = GATES[task]
    before = [max(i for i, row in enumerate(rows, 1) if row.split()[1] == step) for step in "ABJ"]
    current, states = _select(build, rows)
    files = ["missing" if got is None else "ok" if got == want else "different"
             for got, want in zip(actual, required)]
    history = [_select(build, rows[:end])[1] == ["pass"] * 3 for end in (4, 7, 10)]
    return dict(before=before, current=current, states=states, files=files, history=history,
                release=states == ["pass"] * 3 and files == ["ok"] * 2)


PROOF_ANSWERS = {task: _proof_answer(task) for task in GATES}


def proof_checks(task, answer):
    target = PROOF_ANSWERS[task]
    for field in ("before", "current"):
        _array(answer[field], int, 3)
    _array(answer["history"], bool, 3)
    _array(answer["states"], str, 3)
    _array(answer["files"], str, 2)
    if (type(answer["release"]) is not bool or any(state not in STATES for state in answer["states"])
            or any(v not in ("ok", "different", "missing") for v in answer["files"])):
        raise ValueError("invalid evidence state")
    _, required, actual, _ = GATES[task]
    with TemporaryDirectory(prefix="audit-") as folder:
        root = Path(folder)
        for name, content in zip("AB", actual):
            if content is not None:
                (root / name).write_bytes(content.encode("utf-8"))
        files = _inspect(root, required)
    gate = "hidden.release" if target["release"] else "hidden.hold.release"
    return {"public.diagnosis": answer["before"] == target["before"],
            "hidden.evidence.receipts": answer["current"] == target["current"],
            "hidden.evidence.states": answer["states"] == target["states"],
            "hidden.evidence.files": answer["files"] == files == target["files"],
            "hidden.history": answer["history"] == target["history"],
            gate: answer["release"] == target["release"]}
