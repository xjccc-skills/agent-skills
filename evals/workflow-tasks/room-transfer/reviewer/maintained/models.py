from __future__ import annotations
from dataclasses import dataclass


@dataclass(frozen=True)
class Transfer:
    request_id: str
    recipient: str
    amount: int
    expected_revision: int
    note: str | None = None


def error(code):
    return {"status": "error", "code": code}


def parse(body):
    if not isinstance(body, dict):
        return None
    required = {"request_id", "recipient", "amount", "expected_revision"}
    if set(body) not in (required, required | {"note"}):
        return None
    if (not isinstance(body["request_id"], str) or not body["request_id"]
            or not isinstance(body["recipient"], str) or not body["recipient"]
            or type(body["amount"]) is not int or body["amount"] <= 0
            or type(body["expected_revision"]) is not int or body["expected_revision"] < 0):
        return None
    note = body.get("note")
    if "note" in body and (not isinstance(note, str) or not note.strip() or len(note.strip()) > 40):
        return None
    return Transfer(**{**body, "note": note.strip() if note is not None else None})
