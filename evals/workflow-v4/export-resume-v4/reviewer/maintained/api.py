from service import Service
from store import Store

class API:
    def __init__(self):
        self.store = Store()
        self.service = Service(self.store)
    def submit(self, job, request):
        return self.service.submit(job, request)
    def claim(self, job, now):
        return self.service.claim(job, now)
    def finish(self, job, attempt, now, result=None):
        return self.service.finish(job, attempt, now, result)
    def read(self, job):
        return self.store.read(job)
    def cancel(self, job):
        return self.service.cancel(job)
