from copy import deepcopy
from models import parse, result


class Service:
    def __init__(self, store):
        self.store = store
        self.active = None
        self.counter = 0
        self.latest = None

    def activate(self, owner, session):
        if self.active != (owner, session):
            self.latest = None
        self.active = (owner, session)
        return self.view()

    def view(self):
        if self.active is None:
            return result("inactive")
        return result("ok", draft=self.store.read(self.active[0]))

    def begin(self, source_id):
        if self.active is None:
            return result("inactive")
        self.counter += 1
        self.latest = {"ticket": self.counter, "proposal": None, "receipt": None}
        return result("pending", ticket=self.counter)

    def _active_ticket(self, ticket):
        return type(ticket) is int and self.latest is not None and self.latest["ticket"] == ticket

    def complete(self, ticket, fields):
        if self.active is None:
            return result("inactive")
        if not self._active_ticket(ticket) or self.latest["receipt"] is not None:
            return result("stale")
        proposal = parse(fields)
        if proposal is None:
            return result("invalid")
        self.latest["proposal"] = proposal
        return result("ready", proposal=deepcopy(proposal))

    def save(self, ticket, expected_revision):
        if self.active is None:
            return result("inactive")
        if not self._active_ticket(ticket):
            return result("stale")
        current = self.latest
        if current["receipt"] is not None:
            if current["receipt"][0] != expected_revision:
                return result("conflict")
            return deepcopy(current["receipt"][1])
        if current["proposal"] is None:
            return result("pending")
        draft = self.store.replace(self.active[0], current["proposal"], expected_revision)
        if draft is None:
            return result("stale")
        receipt = result("ok", draft=draft)
        current["receipt"] = (expected_revision, receipt)
        return deepcopy(receipt)

    def discard(self, ticket):
        if self.active is None:
            return result("inactive")
        if not self._active_ticket(ticket) or self.latest["receipt"] is not None:
            return result("stale")
        self.latest = None
        return result("ok")

    def edit(self, fields, expected_revision):
        if self.active is None:
            return result("inactive")
        draft_fields = parse(fields)
        if draft_fields is None:
            return result("invalid")
        draft = self.store.replace(self.active[0], draft_fields, expected_revision)
        if draft is None:
            return result("stale")
        return result("ok", draft=draft)
