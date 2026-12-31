from models import result
from store import StorageError


class API:
    def __init__(self, service):
        self.service = service

    def activate(self, owner, session):
        if not isinstance(owner, str) or not owner or not isinstance(session, str) or not session:
            return result("invalid")
        return self.service.activate(owner, session)

    def begin(self, source_id):
        if not isinstance(source_id, str) or not source_id:
            return result("invalid")
        return self.service.begin(source_id)

    def complete(self, ticket, fields):
        return self.service.complete(ticket, fields)

    def save(self, ticket, expected_revision):
        if type(expected_revision) is not int or expected_revision < 0:
            return result("invalid")
        try:
            return self.service.save(ticket, expected_revision)
        except StorageError:
            return result("storage")

    def edit(self, fields, expected_revision):
        if type(expected_revision) is not int or expected_revision < 0:
            return result("invalid")
        try:
            return self.service.edit(fields, expected_revision)
        except StorageError:
            return result("storage")

    def discard(self, ticket):
        return self.service.discard(ticket)

    def view(self):
        return self.service.view()
