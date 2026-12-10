"""User accounts with Firebase Authentication and saved data in Cloud Firestore."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

import firebase_admin
from firebase_admin import auth, credentials, firestore
import httpx


SESSION_LIFETIME = timedelta(days=7)
IDENTITY_URL = "https://identitytoolkit.googleapis.com/v1/accounts"
PROFILE_FIELDS = (
    "company_name", "sector", "stage", "team_size", "founding_year", "fx_exposure", "cash_floor", "notes",
)


class AccountError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


# Firebase Auth REST error codes -> what the user sees
AUTH_ERRORS = {
    "EMAIL_EXISTS": (409, "الإيميل ده عليه حساب بالفعل."),
    "INVALID_LOGIN_CREDENTIALS": (401, "الإيميل أو كلمة المرور غلط."),
    "EMAIL_NOT_FOUND": (401, "الإيميل أو كلمة المرور غلط."),
    "INVALID_PASSWORD": (401, "الإيميل أو كلمة المرور غلط."),
    "USER_DISABLED": (403, "الحساب ده متوقف."),
    "TOO_MANY_ATTEMPTS_TRY_LATER": (429, "محاولات كتير. جرّب تاني بعد شوية."),
}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def user_from_claims(claims: dict) -> dict:
    return {"id": claims["uid"], "name": claims.get("name") or claims.get("email", ""), "email": claims.get("email", "")}


class FirebaseIdentity:
    """Sign-up and sign-in through the Firebase Auth REST API, sessions through the Admin SDK."""

    def __init__(self, api_key: str, app):
        self.api_key = api_key
        self.app = app

    def _call(self, action: str, body: dict) -> dict:
        response = httpx.post(f"{IDENTITY_URL}:{action}", params={"key": self.api_key},
                              json={**body, "returnSecureToken": True}, timeout=15)
        if response.status_code == 200:
            return response.json()
        code = response.json().get("error", {}).get("message", "").split(" ")[0]
        status, message = AUTH_ERRORS.get(code, (502, "خدمة تسجيل الدخول مش متاحة دلوقتي."))
        raise AccountError(status, message)

    def sign_up(self, name: str, email: str, password: str) -> str:
        created = self._call("signUp", {"email": email, "password": password})
        auth.update_user(created["localId"], display_name=name, app=self.app)
        # sign in again so the token carries the display name
        return self.sign_in(email, password)

    def sign_in(self, email: str, password: str) -> str:
        return self._call("signInWithPassword", {"email": email, "password": password})["idToken"]

    def session_cookie(self, id_token: str) -> str:
        cookie = auth.create_session_cookie(id_token, expires_in=SESSION_LIFETIME, app=self.app)
        return cookie.decode() if isinstance(cookie, bytes) else cookie

    def verify(self, cookie: str, check_revoked: bool = False) -> dict | None:
        try:
            # allow for a few seconds of difference between this machine's clock and Google's
            claims = auth.verify_session_cookie(cookie, check_revoked=check_revoked, app=self.app,
                                                clock_skew_seconds=10)
        except (ValueError, auth.InvalidSessionCookieError, auth.ExpiredSessionCookieError,
                auth.RevokedSessionCookieError, auth.UserDisabledError):
            return None
        return user_from_claims(claims)

    def revoke(self, uid: str) -> None:
        auth.revoke_refresh_tokens(uid, app=self.app)


class AccountStore:
    """users/{uid} holds the profile; conversations and messages are subcollections under it."""

    def __init__(self, db):
        self.db = db

    def _user(self, uid: str):
        return self.db.collection("users").document(uid)

    def save_user(self, user: dict) -> None:
        self._user(user["id"]).set({"name": user["name"], "email": user["email"], "created_at": now()}, merge=True)

    def get_profile(self, uid: str) -> dict | None:
        snapshot = self._user(uid).get()
        profile = snapshot.to_dict().get("profile") if snapshot.exists else None
        return {field: profile.get(field) for field in PROFILE_FIELDS} if profile else None

    def save_profile(self, uid: str, profile: dict) -> None:
        values = {field: profile[field] for field in PROFILE_FIELDS}
        self._user(uid).set({"profile": values, "profile_updated_at": now()}, merge=True)

    def list_conversations(self, uid: str) -> list[dict]:
        chats = self._user(uid).collection("conversations").order_by("updated_at", direction="DESCENDING")
        return [{"id": chat.id, **chat.to_dict()} for chat in chats.stream()]

    def create_conversation(self, uid: str, title: str) -> dict:
        created = now()
        chat = self._user(uid).collection("conversations").document()
        chat.set({"title": title, "created_at": created, "updated_at": created})
        return {"id": chat.id, "title": title, "updated_at": created}

    def _chat(self, uid: str, chat_id: str):
        chat = self._user(uid).collection("conversations").document(chat_id)
        return chat if chat.get().exists else None

    def conversation_messages(self, uid: str, chat_id: str) -> list[dict] | None:
        chat = self._chat(uid, chat_id)
        if chat is None:
            return None
        messages = chat.collection("messages").order_by("created_at").stream()
        return [{"question": item.to_dict()["question"], "answer": json.loads(item.to_dict()["answer"])}
                for item in messages]

    def add_message(self, uid: str, chat_id: str, question: str, answer: dict) -> bool:
        chat = self._chat(uid, chat_id)
        if chat is None:
            return False
        saved = now()
        # stored as text: Firestore does not allow arrays inside arrays, which some answers contain
        chat.collection("messages").document().set(
            {"question": question, "answer": json.dumps(answer, ensure_ascii=False), "created_at": saved})
        chat.set({"updated_at": saved}, merge=True)
        return True


@dataclass(frozen=True)
class Accounts:
    identity: FirebaseIdentity
    store: AccountStore


def connect(credentials_file: Path, api_key: str) -> Accounts:
    if not api_key or not credentials_file.exists():
        raise RuntimeError("Login needs FIREBASE_WEB_API_KEY and the service account file in FIREBASE_CREDENTIALS.")
    try:
        app = firebase_admin.get_app()
    except ValueError:
        app = firebase_admin.initialize_app(credentials.Certificate(str(credentials_file)))
    return Accounts(FirebaseIdentity(api_key, app), AccountStore(firestore.client(app)))
