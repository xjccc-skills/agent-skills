from models import error, parse
from store import StorageError


class API:
    def __init__(self, service):
        self.service = service

    def transfer(self, owner, room, session, actor, body):
        if not all(isinstance(item, str) and item for item in (owner, room, session, actor)):
            return error("invalid")
        request = parse(body)
        if request is None:
            return error("invalid")
        try:
            return self.service.transfer(owner, room, session, actor, request)
        except StorageError:
            return error("storage")
