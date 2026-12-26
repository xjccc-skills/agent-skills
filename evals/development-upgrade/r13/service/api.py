from feed import feed
from health import health
from invoice import invoice
from rate import rate
from reward import reward


def dispatch(op, **data):
    if op == "pass":
        cost = rate(data["price"], data["junior"])
        credit = reward(data["points"])
        return {"charge": max(0, cost - credit)}
    methods = {"feed": feed, "health": health, "invoice": invoice, "rate": rate, "reward": reward}
    return methods[op](**data)
