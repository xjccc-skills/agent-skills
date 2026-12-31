from prints import prints
from subtotal import subtotal
from discount import discount
from due import due
from capacity import capacity
from reserved import reserved
from seconds import seconds
from failure import failure


def invoice(images, sets, matte, coupon, prepaid, void):
    n = prints(images, sets)
    cents = subtotal(n, matte)
    saved = discount(cents, coupon)
    return [n, cents, saved, due(cents, saved, prepaid, void)]


def dispatch(op, **data):
    if op == "quota":
        held = reserved(data["pending"], data["running"])
        return dict(available=capacity(data["limit"], held), held=held)
    if op == "quote":
        return dict(delay=seconds(data["minutes"]), failed=failure(data["status"]), revision=data["revision"])
    operations = (invoice, prints, subtotal, discount, due, capacity, reserved, seconds, failure)
    return {fn.__name__: fn for fn in operations}[op](**data)
