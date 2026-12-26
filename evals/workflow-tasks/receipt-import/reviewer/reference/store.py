from copy import deepcopy


class StorageError(Exception):
    pass


class Store:
    def __init__(self):
        self._drafts = {}
        self.fail_next_write = False

    def read(self, owner):
        return deepcopy(self._drafts.get(owner, {"revision": 0, "fields": None}))

    def replace(self, owner, fields, expected_revision):
        draft = self.read(owner)
        if draft["revision"] != expected_revision:
            return None
        if self.fail_next_write:
            self.fail_next_write = False
            raise StorageError()
        draft = {"revision": expected_revision + 1, "fields": deepcopy(fields)}
        self._drafts[owner] = draft
        return deepcopy(draft)
