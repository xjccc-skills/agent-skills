"""Offline draft synchronization model."""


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

    def read(self, session, draft_id):
        draft = self._drafts.get(draft_id, {"revision": 0, "title": "", "note": ""})
        return {"status": "ok", "draft": draft.copy()}

    def save(self, session, draft_id, base_revision, patch, operation_id):
        draft = self.read(session, draft_id)["draft"]
        if base_revision != draft["revision"]:
            return {"status": "stale", "draft": draft}
        draft.update(patch)
        draft["revision"] += 1
        self._drafts[draft_id] = draft
        result = {"status": "ok", "draft": draft.copy()}
        self._receipts[operation_id] = result
        return result
