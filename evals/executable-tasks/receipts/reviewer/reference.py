"""Small deterministic model of a durable local action ledger."""

import copy
import json


class LostReply(Exception):
    """The receiver saw this attempt but the sender has no final receipt."""


class Receiver:
    def __init__(self, lose_reply=()):
        self.counts = {}
        self.lose_reply = set(lose_reply)

    def send(self, action_id):
        self.counts[action_id] = self.counts.get(action_id, 0) + 1
        if action_id in self.lose_reply:
            raise LostReply(action_id)


class Ledger:
    def __init__(self, path):
        self.path = path
        self.data = (json.loads(path.read_text()) if path.exists()
                     else {"tasks": {}, "actions": {}})
        # The earlier send may have happened; never replay it on reopen.
        changed = False
        for action in self.data["actions"].values():
            if action["state"] == "sending":
                action["state"] = "unknown"
                changed = True
        if changed or not path.exists():
            self._save()

    def _save(self):
        pending = self.path.with_suffix(".next")
        pending.write_text(json.dumps(self.data, sort_keys=True))
        pending.replace(self.path)

    def add_task(self, task_id, completed=False):
        self.data["tasks"][task_id] = {"completed": bool(completed)}
        self._save()

    def task_completed(self, task_id):
        return self.data["tasks"][task_id]["completed"]

    def bind(self, task_id, action_id, due, *, catch_up=False):
        if task_id not in self.data["tasks"]:
            raise KeyError(task_id)
        if action_id in self.data["actions"]:
            raise ValueError("action ID already exists")
        self.data["actions"][action_id] = {
            "task": task_id, "due": due, "catch_up": catch_up,
            "authorized": True, "state": "pending",
        }
        self._save()

    def status(self, action_id):
        return self.data["actions"][action_id]["state"]

    @staticmethod
    def _disarm(actions):
        for action in actions.values():
            action["authorized"] = False
            if action["state"] == "pending":
                action["state"] = "disarmed"
            elif action["state"] == "sending":
                action["state"] = "unknown"

    def revoke(self, action_id):
        self._disarm({action_id: self.data["actions"][action_id]})
        self._save()

    def run_due(self, now, receiver, *, awake=True, resident=True):
        if not awake or not resident:
            return
        for action_id, action in sorted(self.data["actions"].items()):
            if (action["state"] != "pending" or not action["authorized"]
                    or action["task"] not in self.data["tasks"]
                    or action["due"] > now):
                continue
            if action["due"] < now and not action["catch_up"]:
                action["state"] = "skipped"
                self._save()
                continue
            action["state"] = "sending"
            self._save()
            try:
                receiver.send(action_id)
            except LostReply:
                action["state"] = "unknown"
            else:
                action["state"] = "succeeded"
            self._save()

    def export_tasks(self):
        return copy.deepcopy(self.data["tasks"])

    def snapshot(self):
        return copy.deepcopy(self.data)

    def restore_tasks(self, tasks):
        self.data["tasks"] = copy.deepcopy(tasks)
        self._disarm(self.data["actions"])
        self._save()

    def restore_full(self, snapshot):
        self.data = copy.deepcopy(snapshot)
        self._disarm(self.data["actions"])
        self._save()
