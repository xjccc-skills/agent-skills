from boarding import boarding
from fare import fare
from payable import payable
from remaining import remaining
from slack import slack
from zones import zones


def ticket(origin, destination, student, credit):
    count = zones(origin, destination)
    price = fare(count, student)
    return [count, price, payable(price, credit)]


def dispatch(op, **data):
    if op == "inventory":
        return dict(free=remaining(data["seats"], data["taken"]),
                    boardable=boarding(data["active"], data["locked"]))
    if op == "schedule":
        return dict(slack=slack(**data))
    operations = {fn.__name__: fn for fn in (ticket, zones, fare, payable, remaining, boarding, slack)}
    return operations[op](**data)
