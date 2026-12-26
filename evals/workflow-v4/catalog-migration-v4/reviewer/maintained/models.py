from copy import deepcopy
def text(s):
    if not isinstance(s,str) or not s.strip():
        raise ValueError("invalid name")
    return s.strip()
def convert(old):
    if type(old.get("schema")) is not int or old["schema"] not in (1,2):
        raise ValueError("unsupported schema")
    if old["schema"] == 2:
        return deepcopy(old)
    items={}
    for row in old["items"]:
        key=row["id"]
        if not isinstance(key,str) or not key or key in items:
            raise ValueError("invalid or duplicate key")
        items[key]={"name":text(row["title"]),"legacy":deepcopy(row.get("legacy",{}))}
    order=list(old["order"])
    if len(set(order)) != len(order) or set(order) != set(items):
        raise ValueError("bad order")
    return {"schema":2,"revision":0,"items":items,"order":order,"meta":deepcopy(old.get("meta",{}))}
