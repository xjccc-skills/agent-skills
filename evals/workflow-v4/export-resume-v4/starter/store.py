from copy import deepcopy

class Store:
    def __init__(self):
        self.rows = {}
        self.fail_next_commit = False
    def read(self, key):
        return self.rows.get(key)
    def save(self, key, row):
        self.rows[key] = row
        if self.fail_next_commit:
            self.fail_next_commit = False
            raise OSError("commit failed")
        self.rows[key] = deepcopy(row)
