"""Offline draft synchronization model."""


def _empty_draft():
    return {"revision": 0, "title": "", "note": ""}


def _response(status, draft):
    return {"status": status, "draft": draft.copy()}


def _valid_save(base_revision, patch, operation_id):
    return (
        type(base_revision) is int
        and base_revision >= 0
        and isinstance(operation_id, str)
        and bool(operation_id)
        and isinstance(patch, dict)
        and bool(patch)
        and all(key in ("title", "note") and isinstance(value, str)
                for key, value in patch.items())
    )


class Store:
    def __init__(self):
        self._generation = 0
        self._active = None
        self._account = None
        self._drafts = {}
        self._receipts = {}

    def activate(self, account):
        self._generation += 1
        self._active = self._generation
        self._account = account
        return self._active

    def _is_active(self, session):
        return (self._active is not None
                and type(session) is type(self._active)
                and session == self._active)

    def _snapshot(self, key):
        return self._drafts.get(key, _empty_draft())

    def read(self, session, draft_id):
        if not self._is_active(session):
            return {"status": "inactive"}
        return _response("ok", self._snapshot((self._account, draft_id)))

    def save(self, session, draft_id, base_revision, patch, operation_id):
        if not self._is_active(session):
            return {"status": "inactive"}
        if not _valid_save(base_revision, patch, operation_id):
            return {"status": "invalid"}

        draft_key = self._account, draft_id
        receipt_key = (*draft_key, operation_id)
        if receipt_key in self._receipts:
            saved_base, saved_patch, snapshot = self._receipts[receipt_key]
            if base_revision != saved_base or patch != saved_patch:
                return {"status": "operation_conflict"}
            return _response("ok", snapshot)

        previous = self._snapshot(draft_key)
        if previous["revision"] != base_revision:
            return _response("stale", previous)

        snapshot = {**previous, **patch, "revision": base_revision + 1}
        self._drafts[draft_key] = snapshot
        self._receipts[receipt_key] = (base_revision, patch.copy(), snapshot)
        return _response("ok", snapshot)
