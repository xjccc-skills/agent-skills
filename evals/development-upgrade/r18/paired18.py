"""Compare each arm against the same task, model and runner."""
from totals18 import audited, write


def comparisons(rows):
    data = {(r["tier"], r["task"], r["arm"]): r for r in rows}
    for candidate in rows:
        if candidate["arm"] != "r18":
            continue
        for arm in ("blank", "r17"):
            base = data[candidate["tier"], candidate["task"], arm]
            if base["job"] != candidate["job"]:
                raise ValueError("comparison spans different runners")
            delta = {"delta_"+k: int(candidate[k])-int(base[k]) for k in
                     ("fixed", "missed", "retries", "effective", "tokens", "retry_tokens")}
            yield dict(job=base["job"], tier=base["tier"], task=base["task"], baseline=arm,
                       order=base["order"], before=base["history"], after=candidate["history"],
                       **delta, delta_seconds=f'{(candidate["nanos"] - base["nanos"])/1e9:.3f}')


if __name__ == "__main__":
    write(list(comparisons(audited())))
