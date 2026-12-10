"""In-memory stand-ins for Firebase Auth and Cloud Firestore, so account tests run offline."""

from itertools import count

from src.accounts.firebase import AccountError, AccountStore, Accounts, AUTH_ERRORS


class FakeIdentity:
    def __init__(self):
        self.users = {}
        self.revoked_before = {}
        self.issued = count(1)
        self.dead_cookies = set()
        self.cookies = {}

    def sign_up(self, name, email, password):
        if email in self.users:
            raise AccountError(*AUTH_ERRORS["EMAIL_EXISTS"])
        self.users[email] = {"uid": f"uid{len(self.users) + 1}", "name": name, "password": password}
        return self.sign_in(email, password)

    def sign_in(self, email, password):
        user = self.users.get(email)
        if user is None or user["password"] != password:
            raise AccountError(*AUTH_ERRORS["INVALID_LOGIN_CREDENTIALS"])
        return f"id-token:{email}"

    def session_cookie(self, id_token):
        number = next(self.issued)
        self.cookies[f"cookie{number}"] = (number, id_token.removeprefix("id-token:"))
        return f"cookie{number}"

    def verify(self, cookie, check_revoked=False):
        if cookie in self.dead_cookies or cookie not in self.cookies:
            return None
        number, email = self.cookies[cookie]
        user = self.users[email]
        if check_revoked and number <= self.revoked_before.get(user["uid"], 0):
            return None
        return {"id": user["uid"], "name": user["name"], "email": email}

    def revoke(self, uid):
        self.revoked_before[uid] = next(self.issued)


class Snapshot:
    def __init__(self, doc_id, data):
        self.id = doc_id
        self.exists = data is not None
        self._data = data

    def to_dict(self):
        return dict(self._data) if self._data is not None else None


class Document:
    def __init__(self, store, path):
        self.store = store
        self.path = path
        self.id = path[-1]

    def get(self):
        return Snapshot(self.id, self.store.get(self.path))

    def set(self, data, merge=False):
        current = self.store.get(self.path) if merge else None
        self.store[self.path] = {**(current or {}), **data}

    def collection(self, name):
        return Collection(self.store, self.path + (name,))


class Collection:
    ids = count(1)

    def __init__(self, store, path, order=None):
        self.store = store
        self.path = path
        self.order = order

    def document(self, doc_id=None):
        return Document(self.store, self.path + (doc_id or f"doc{next(self.ids)}",))

    def order_by(self, field, direction="ASCENDING"):
        return Collection(self.store, self.path, (field, direction == "DESCENDING"))

    def stream(self):
        docs = [Snapshot(path[-1], data) for path, data in self.store.items()
                if len(path) == len(self.path) + 1 and path[:-1] == self.path]
        if self.order:
            field, descending = self.order
            docs.sort(key=lambda snapshot: snapshot.to_dict()[field], reverse=descending)
        return iter(docs)


class FakeFirestore:
    def __init__(self):
        self.documents = {}

    def collection(self, name):
        return Collection(self.documents, (name,))


def fake_accounts():
    return Accounts(FakeIdentity(), AccountStore(FakeFirestore()))
