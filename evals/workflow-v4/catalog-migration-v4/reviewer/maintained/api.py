from service import Service
from store import Store
class API:
    def __init__(self, snapshot):
        self.store = Store(snapshot)
        self.service = Service(self.store)
    def migrate(self):
        return self.service.migrate()
    def read(self):
        return self.store.read()
    def rename(self, item, name, revision):
        return self.service.rename(item,name,revision)
    def tag(self,item,tag,revision):
        return self.service.tag(item,tag,revision)
