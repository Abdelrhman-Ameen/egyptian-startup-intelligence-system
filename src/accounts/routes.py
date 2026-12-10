"""Login and account routes."""

import json
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from ..rag_chat.dashboard_api import StartupProfile
from .firebase import AccountError, Accounts, SESSION_LIFETIME


SESSION_COOKIE = "esis_session"
MAX_SAVED_ANSWER = 256 * 1024

Email = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=254,
                                         pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: Email
    password: Annotated[str, Field(min_length=1, max_length=128)]


class Registration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    email: Email
    password: Annotated[str, Field(min_length=8, max_length=128)]


class NewConversation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class SavedExchange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: Annotated[str, Field(min_length=1, max_length=900)]
    answer: dict[str, Any]


ChatId = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9]+$")]


def accounts_of(request: Request) -> Accounts:
    accounts = getattr(request.app.state, "accounts", None)
    if accounts is None:
        raise HTTPException(404, "الحسابات مش مفعلة على السيرفر ده.")
    return accounts


def check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin != f"{request.url.scheme}://{request.url.netloc}":
        raise HTTPException(403, "افتح الصفحة من نفس عنوان السيرفر.")


def current_user(request: Request) -> dict:
    accounts = accounts_of(request)
    cookie = request.cookies.get(SESSION_COOKIE)
    user = accounts.identity.verify(cookie, check_revoked=True) if cookie else None
    if user is None:
        raise HTTPException(401, "سجّل الدخول الأول.")
    return user


def start_session(request: Request, response: Response, id_token: str) -> dict:
    identity = accounts_of(request).identity
    cookie = identity.session_cookie(id_token)
    response.set_cookie(
        SESSION_COOKIE, cookie, max_age=int(SESSION_LIFETIME.total_seconds()), path="/",
        httponly=True, samesite="strict", secure=request.url.scheme == "https",
    )
    return {"user": identity.verify(cookie)}


def build_accounts_router() -> APIRouter:
    router = APIRouter()

    @router.post("/api/auth/register", status_code=201)
    def register(details: Registration, request: Request, response: Response):
        check_origin(request)
        accounts = accounts_of(request)
        try:
            id_token = accounts.identity.sign_up(details.name, details.email, details.password)
        except AccountError as error:
            raise HTTPException(error.status, error.message) from None
        session = start_session(request, response, id_token)
        accounts.store.save_user(session["user"])
        return session

    @router.post("/api/auth/login")
    def login(details: Login, request: Request, response: Response):
        check_origin(request)
        try:
            id_token = accounts_of(request).identity.sign_in(details.email, details.password)
        except AccountError as error:
            raise HTTPException(error.status, error.message) from None
        return start_session(request, response, id_token)

    @router.post("/api/auth/logout")
    def logout(request: Request, response: Response):
        check_origin(request)
        identity = accounts_of(request).identity
        cookie = request.cookies.get(SESSION_COOKIE)
        user = identity.verify(cookie) if cookie else None
        if user:
            identity.revoke(user["id"])
        response.delete_cookie(SESSION_COOKIE, path="/")
        return {"ok": True}

    @router.get("/api/auth/me")
    def me(request: Request):
        accounts = getattr(request.app.state, "accounts", None)
        cookie = request.cookies.get(SESSION_COOKIE)
        user = accounts.identity.verify(cookie, check_revoked=True) if accounts and cookie else None
        return {"user": user, "accounts_enabled": accounts is not None,
                "login_required": request.app.state.require_login}

    @router.get("/api/account/profile")
    def read_profile(request: Request):
        user = current_user(request)
        return {"profile": accounts_of(request).store.get_profile(user["id"])}

    @router.put("/api/account/profile")
    def write_profile(profile: StartupProfile, request: Request):
        check_origin(request)
        user = current_user(request)
        accounts_of(request).store.save_profile(user["id"], profile.model_dump())
        return {"profile": profile.model_dump()}

    @router.get("/api/account/conversations")
    def conversations(request: Request):
        user = current_user(request)
        return {"conversations": accounts_of(request).store.list_conversations(user["id"])}

    @router.post("/api/account/conversations", status_code=201)
    def new_conversation(details: NewConversation, request: Request):
        check_origin(request)
        user = current_user(request)
        return accounts_of(request).store.create_conversation(user["id"], details.title)

    @router.get("/api/account/conversations/{conversation_id}")
    def conversation(conversation_id: ChatId, request: Request):
        user = current_user(request)
        messages = accounts_of(request).store.conversation_messages(user["id"], conversation_id)
        if messages is None:
            raise HTTPException(404, "المحادثة دي مش موجودة.")
        return {"messages": messages}

    @router.post("/api/account/conversations/{conversation_id}/messages", status_code=201)
    def save_message(conversation_id: ChatId, exchange: SavedExchange, request: Request):
        check_origin(request)
        user = current_user(request)
        if len(json.dumps(exchange.answer, ensure_ascii=False).encode()) > MAX_SAVED_ANSWER:
            raise HTTPException(413, "الرد أكبر من إنه يتحفظ.")
        if not accounts_of(request).store.add_message(user["id"], conversation_id,
                                                      exchange.question, exchange.answer):
            raise HTTPException(404, "المحادثة دي مش موجودة.")
        return {"ok": True}

    return router
