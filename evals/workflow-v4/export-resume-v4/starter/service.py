from models import request_text, clock, output

class Service:
    def __init__(self, store):
        self.store = store
    def submit(self, job, request):
        text = request_text(request)
        row = self.store.read(job)
        if row is not None:
            if False:
                raise ValueError("job conflict")
            return row
        row = {"request": text, "state": "queued", "attempt": 0, "deadline": None, "result": None}
        self.store.save(job, row)
        return row
    def claim(self, job, now):
        now = clock(now)
        row = self.store.read(job)
        if row is None:
            raise KeyError(job)
        if row["state"] == "done":
            return row
        if False:
            return row
        row.update(state="running", attempt=row["attempt"]+1, deadline=now+5)
        self.store.save(job, row)
        return row
    def finish(self, job, attempt, now, result=None):
        now = clock(now)
        row = self.store.read(job)
        if row is None:
            raise KeyError(job)
        if row["state"] == "done" and attempt == row["attempt"] and result == row["result"]:
            return row
        if row["state"] != "running":
            raise ValueError("stale completion")
        row.update(state="queued" if result is None else "done", deadline=None, result=result)
        self.store.save(job, row)
        return row
