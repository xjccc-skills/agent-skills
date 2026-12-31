from blocks import blocks
from delta import delta
from excess import excess
from exported import exported
from surplus import surplus
from valid import valid


def meter(start, end, quota):
    energy = delta(start, end)
    count = blocks(energy)
    return [energy, count, excess(count, quota)]


def dispatch(op, **data):
    if op == "supply":
        available = surplus(data["made"], data["used"], data["reserve"])
        return dict(available=available, exported=exported(available, data["limit"], data["paused"]))
    if op == "telemetry":
        return dict(validData=valid(**data))
    operations = {fn.__name__: fn for fn in (delta, blocks, excess, meter, surplus, exported, valid)}
    return operations[op](**data)
