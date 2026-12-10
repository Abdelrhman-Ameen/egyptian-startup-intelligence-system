import json

import pytest
from fastapi.testclient import TestClient

from scripts.rag_library import build_index
from src.rag_chat.app import create_app
from src.rag_chat.settings import Settings
from tests.firebase_fakes import fake_accounts


ANSWER = {
    "status": "answered",
    "route": "historical_indicator",
    "blocks": [{"text": "التضخم السنوي في مصر 2024 كان 28.3%.", "citations": [1]}],
    "sources": [],
    "references": [],
    "limitations": "",
    "context_update": {"previous_questions": ["كام التضخم في مصر 2024؟"], "pending_clarification": ""},
}


@pytest.fixture(scope="module")
def evidence(tmp_path_factory):
    file = tmp_path_factory.mktemp("auth-evidence") / "source.sqlite"
    build_index(file)
    return file


class EmptyLibrary:
    def __init__(self, path):
        self.database = path

    def search(self, question, country, **kwargs):
        return []


def make_client(evidence, accounts, require_login=True):
    app = create_app(
        settings=Settings(api_key="unit-test-key", require_login=require_login),
        retriever=EmptyLibrary(evidence),
        accounts=accounts,
    )
    return TestClient(app, base_url="http://localhost")


def register(client, email="founder@example.com", name="Founder"):
    return client.post("/api/auth/register", json={"name": name, "email": email, "password": "strong-pass-1"})


def test_pages_and_api_need_login_but_assets_and_login_page_stay_public(evidence):
    with make_client(evidence, fake_accounts()) as client:
        page = client.get("/", follow_redirects=False)
        assert page.status_code == 303
        assert page.headers["location"] == "/login"

        blocked = client.get("/api/samples")
        assert blocked.status_code == 401
        assert blocked.json()["detail"]
        assert "default-src 'self'" in blocked.headers["content-security-policy"]
        assert blocked.headers["cache-control"] == "no-store"

        assert client.post("/financial-import/api/financial-statements/confirm", json={}).status_code == 401
        assert client.get("/login").status_code == 200
        assert client.get("/assets/login.js").status_code == 200
        assert client.get("/financial-import/financial-import-assets/language.js").status_code == 200


def test_logout_ends_the_session_and_login_restores_access(evidence):
    with make_client(evidence, fake_accounts()) as client:
        created = register(client)
        assert created.status_code == 201
        assert created.json()["user"]["email"] == "founder@example.com"
        cookie = created.headers["set-cookie"].lower()
        assert "httponly" in cookie and "samesite=strict" in cookie

        assert client.get("/").status_code == 200
        assert client.get("/api/auth/me").json()["user"]["name"] == "Founder"

        assert client.post("/api/auth/logout").json() == {"ok": True}
        assert client.get("/api/auth/me").json()["user"] is None
        assert client.get("/api/samples").status_code == 401

        assert client.post("/api/auth/login", json={"email": "FOUNDER@example.com ", "password": "strong-pass-1"}
                           ).status_code == 200
        assert client.get("/api/samples").status_code == 200


def test_cookie_kept_after_logout_no_longer_opens_account_data(evidence):
    with make_client(evidence, fake_accounts()) as client:
        register(client)
        old_cookie = client.cookies.get("esis_session")
        client.post("/api/auth/logout")
        client.cookies.set("esis_session", old_cookie)
        assert client.get("/api/account/profile").status_code == 401
        assert client.get("/api/auth/me").json()["user"] is None


def test_wrong_password_unknown_email_and_duplicate_email_are_rejected(evidence):
    with make_client(evidence, fake_accounts()) as client:
        register(client)
        client.post("/api/auth/logout")
        wrong_password = client.post("/api/auth/login", json={"email": "founder@example.com", "password": "nope"})
        unknown_email = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "nope"})
        assert wrong_password.status_code == unknown_email.status_code == 401
        assert wrong_password.json() == unknown_email.json()
        assert register(client).status_code == 409
        short = client.post("/api/auth/register", json={"name": "A", "email": "a@example.com", "password": "short"})
        assert short.status_code == 422


def test_invalid_or_expired_session_cookie_is_refused(evidence):
    accounts = fake_accounts()
    with make_client(evidence, accounts) as client:
        register(client)
        accounts.identity.dead_cookies.add(client.cookies.get("esis_session"))
        assert client.get("/api/auth/me").json()["user"] is None
        assert client.get("/api/samples").status_code == 401


def test_profile_is_saved_without_the_password(evidence):
    accounts = fake_accounts()
    with make_client(evidence, accounts) as client:
        register(client)
        assert client.get("/api/account/profile").json() == {"profile": None}
        profile = {"company_name": "مطعم الفيوم", "sector": "retail_food", "stage": "early_revenue",
                   "team_size": 12, "founding_year": 2023, "fx_exposure": "high", "cash_floor": 50000.0,
                   "notes": "فرع واحد"}
        assert client.put("/api/account/profile", json=profile).status_code == 200
        assert client.get("/api/account/profile").json()["profile"] == profile
    stored = json.dumps(list(accounts.store.db.documents.values()), ensure_ascii=False, default=str)
    assert "strong-pass-1" not in stored


def test_conversations_are_saved_listed_and_private(evidence):
    accounts = fake_accounts()
    with make_client(evidence, accounts) as owner:
        register(owner, email="owner@example.com")
        chat = owner.post("/api/account/conversations", json={"title": "التضخم في مصر"}).json()
        saved = owner.post(f"/api/account/conversations/{chat['id']}/messages",
                           json={"question": "كام التضخم في مصر 2024؟", "answer": ANSWER})
        assert saved.status_code == 201
        listed = owner.get("/api/account/conversations").json()["conversations"]
        assert [item["title"] for item in listed] == ["التضخم في مصر"]
        messages = owner.get(f"/api/account/conversations/{chat['id']}").json()["messages"]
        assert messages == [{"question": "كام التضخم في مصر 2024؟", "answer": ANSWER}]

    with make_client(evidence, accounts) as stranger:
        register(stranger, email="stranger@example.com")
        assert stranger.get("/api/account/conversations").json() == {"conversations": []}
        assert stranger.get(f"/api/account/conversations/{chat['id']}").status_code == 404
        assert stranger.post(f"/api/account/conversations/{chat['id']}/messages",
                             json={"question": "سؤال", "answer": ANSWER}).status_code == 404


def test_account_routes_reject_other_origins(evidence):
    with make_client(evidence, fake_accounts()) as client:
        response = client.post("/api/auth/register", headers={"Origin": "https://evil.example"},
                               json={"name": "A", "email": "a@example.com", "password": "strong-pass-1"})
        assert response.status_code == 403


def test_app_without_login_keeps_working_and_reports_accounts_off(evidence):
    with make_client(evidence, None, require_login=False) as client:
        assert client.get("/").status_code == 200
        assert client.get("/import").status_code == 200
        assert client.get("/api/auth/me").json() == {"user": None, "accounts_enabled": False, "login_required": False}
        assert client.get("/api/account/profile").status_code == 404
