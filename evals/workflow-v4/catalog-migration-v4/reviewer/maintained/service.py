from models import convert,text
class Service:
    def __init__(self, store):
        self.store=store
    def migrate(self):
        before=self.store.read()
        row=convert(before)
        if before["schema"] != row["schema"]:
            self.store.commit(row)
        return row
    def rename(self,item,name,revision):
        before=self.store.read()
        if type(before.get("schema")) is not int or before["schema"] != 2 or type(revision) is not int or revision != before["revision"]:
            raise ValueError("stale or unsupported")
        if item not in before["items"]:
            raise KeyError(item)
        name=text(name)
        if before["items"][item]["name"]==name:
            return before
        before["items"][item]["name"]=name
        before["revision"]+=1
        self.store.commit(before)
        return before
    def tag(self,item,tag,revision):
        before=self.store.read()
        if type(before.get("schema")) is not int or before["schema"] != 2 or type(revision) is not int or revision != before["revision"]:
            raise ValueError("stale or unsupported")
        if item not in before["items"]:
            raise KeyError(item)
        tag=text(tag)
        tags=before["items"][item].get("tags",[])
        if tag in tags:
            return before
        before["items"][item]["tags"]=tags+[tag]
        before["revision"]+=1
        self.store.commit(before)
        return before
