from dataclasses import dataclass


@dataclass(frozen=True)
class Transfer:
    request_id: str
    recipient: str
    amount: int
    expected_revision: int


def error(code):
    return {"status": "error", "code": code}


def parse(body):
    if not isinstance(body, dict):
        return None
    if set(body) != {"request_id", "recipient", "amount", "expected_revision"}:
        return None
    if (not isinstance(body["request_id"], str) or not body["request_id"]
            or not isinstance(body["recipient"], str) or not body["recipient"]
            or not isinstance(body["amount"], int) or body["amount"] <= 0
            or not isinstance(body["expected_revision"], int) or body["expected_revision"] < 0):
        return None
    return Transfer(**body)
