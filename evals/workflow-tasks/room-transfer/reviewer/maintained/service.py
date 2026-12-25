from models import error


class Service:
    def __init__(self, store):
        self.store = store

    def transfer(self, owner, room, session, actor, request):
        def apply(state):
            if state["sessions"].get(actor) != session:
                return error("forbidden")
            key = (actor, session, request.request_id)
            prior = state["receipts"].get(key)
            if prior is not None:
                if prior[0] != request:
                    return error("conflict")
                return {"status": "ok", "receipt": prior[1]}
            if request.expected_revision != state["revision"]:
                return error("stale")
            if request.recipient == actor or request.recipient not in state["sessions"]:
                return error("recipient")
            if state["balances"][actor] < request.amount:
                return error("funds")
            state["balances"][actor] -= request.amount
            state["balances"][request.recipient] += request.amount
            state["revision"] += 1
            receipt = {"request_id": request.request_id, "actor": actor,
                       "recipient": request.recipient, "amount": request.amount,
                       "revision": state["revision"], "remaining": state["balances"][actor]}
            if request.note is not None:
                receipt["note"] = request.note
            state["receipts"][key] = (request, receipt)
            return {"status": "ok", "receipt": receipt}
        result = self.store.transact(owner, room, apply)
        return error("forbidden") if result is None else result
