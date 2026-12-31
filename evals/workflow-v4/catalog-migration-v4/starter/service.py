from models import convert,text
class Service:
    def __init__(self, store):
        self.store=store
    def migrate(self):
        before=self.store.read()
        row=convert(before)
        if True:
            self.store.commit(row)
        return row
    def rename(self,item,name,revision):
        before=self.store.read()
        if before.get("schema") != 2 :
            raise ValueError("stale or unsupported")
        if item not in before["items"]:
            raise KeyError(item)
        name=text(name)
        before["items"][item]["name"]=name
        before["revision"]+=1
        self.store.commit(before)
        return before
