from copy import deepcopy
from threading import RLock


class StorageError(Exception):
    pass


class Store:
    def __init__(self):
        self._states = {}
        self._lock = RLock()
        self.fail_next_commit = False

    def seed(self, owner, room, balances, sessions):
        with self._lock:
            self._states[(owner, room)] = {
                "revision": 0, "balances": dict(balances),
                "sessions": dict(sessions), "receipts": {},
            }

    def snapshot(self, owner, room):
        with self._lock:
            return deepcopy(self._states[(owner, room)])

    def transact(self, owner, room, action):
        with self._lock:
            current = self._states.get((owner, room))
            if current is None:
                return None
            before = deepcopy(current)
            result = action(before)
            if before != current:
                if self.fail_next_commit:
                    self.fail_next_commit = False
                    raise StorageError()
                self._states[(owner, room)] = before
            return deepcopy(result)

    def leave(self, owner, room, actor):
        def change(state):
            state["sessions"].pop(actor, None)
            state["revision"] += 1
        self.transact(owner, room, change)

    def join(self, owner, room, actor, token):
        def change(state):
            state["sessions"][actor] = token
            state["balances"].setdefault(actor, 0)
            state["revision"] += 1
        self.transact(owner, room, change)
