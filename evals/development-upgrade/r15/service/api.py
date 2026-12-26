from allocation import allocation
from inspection import inspection
from stock import stock
from cartons import cartons
from deposit import deposit


def dispatch(op, **data):
    if op == "shipment":
        count = cartons(data["qty"], data["capacity"])
        return {"boxes": count, "charge": deposit(count, data["returned"])}
    methods = {"allocation": allocation, "inspection": inspection, "stock": stock,
               "cartons": cartons, "deposit": deposit}
    return methods[op](**data)
