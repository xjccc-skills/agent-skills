from usage import usage
from energy import energy
from parking import parking
from balance import balance


def receipt(start, end, peak, idle, grace, credit):
    units = usage(start, end)
    charge = energy(units, peak)
    fee = parking(idle, grace)
    return [units, charge, fee, balance(charge, fee, credit)]


def dispatch(op, **data):
    operations = (usage, energy, parking, balance, receipt)
    return {fn.__name__: fn for fn in operations}[op](**data)
