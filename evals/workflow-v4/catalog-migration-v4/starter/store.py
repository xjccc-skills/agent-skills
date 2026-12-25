from copy import deepcopy
class Store:
    def __init__(self, snapshot):
        self.snapshot=deepcopy(snapshot)
        self.fail_next_commit=False
    def read(self):
        return self.snapshot
    def commit(self,row):
        self.snapshot=row
        if self.fail_next_commit:
            self.fail_next_commit=False
            raise OSError("disk commit failed")
        self.snapshot=deepcopy(row)
