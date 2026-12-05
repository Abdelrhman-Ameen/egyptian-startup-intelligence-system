"""Login and account routes."""

import json
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from ..rag_chat.dashboard_api import StartupProfile
from . import database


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


def accounts_path(request: Request):
    path = getattr(request.app.state, "accounts_db", None)
    if path is None:
        raise HTTPException(404, "الحسابات مش مفعلة على السيرفر ده.")
    return path


def check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin != f"{request.url.scheme}://{request.url.netloc}":
        raise HTTPException(403, "افتح الصفحة من نفس عنوان السيرفر.")


def current_user(request: Request) -> dict:
    path = accounts_path(request)
    token = request.cookies.get(SESSION_COOKIE)
    user = database.session_user(path, token) if token else None
    if user is None:
        raise HTTPException(401, "سجّل الدخول الأول.")
    return user


def start_session(request: Request, response: Response, user: dict) -> dict:
    token = database.create_session(accounts_path(request), user["id"])
    response.set_cookie(
        SESSION_COOKIE, token, max_age=int(database.SESSION_LIFETIME.total_seconds()), path="/",
        httponly=True, samesite="strict", secure=request.url.scheme == "https",
    )
    return {"user": user}


def build_accounts_router() -> APIRouter:
    router = APIRouter()

    @router.post("/api/auth/register", status_code=201)
    def register(details: Registration, request: Request, response: Response):
        check_origin(request)
        user = database.create_user(accounts_path(request), details.name, details.email, details.password)
        if user is None:
            raise HTTPException(409, "الإيميل ده عليه حساب بالفعل.")
        return start_session(request, response, user)

    @router.post("/api/auth/login")
    def login(details: Login, request: Request, response: Response):
        check_origin(request)
        user = database.check_login(accounts_path(request), details.email, details.password)
        if user is None:
            raise HTTPException(401, "الإيميل أو كلمة المرور غلط.")
        return start_session(request, response, user)

    @router.post("/api/auth/logout")
    def logout(request: Request, response: Response):
        check_origin(request)
        if token := request.cookies.get(SESSION_COOKIE):
            database.delete_session(accounts_path(request), token)
        response.delete_cookie(SESSION_COOKIE, path="/")
        return {"ok": True}

    @router.get("/api/auth/me")
    def me(request: Request):
        path = getattr(request.app.state, "accounts_db", None)
        token = request.cookies.get(SESSION_COOKIE)
        user = database.session_user(path, token) if path and token else None
        return {"user": user, "accounts_enabled": path is not None,
                "login_required": request.app.state.require_login}

    @router.get("/api/account/profile")
    def read_profile(request: Request):
        user = current_user(request)
        return {"profile": database.get_profile(accounts_path(request), user["id"])}

    @router.put("/api/account/profile")
    def write_profile(profile: StartupProfile, request: Request):
        check_origin(request)
        user = current_user(request)
        database.save_profile(accounts_path(request), user["id"], profile.model_dump())
        return {"profile": profile.model_dump()}

    @router.get("/api/account/conversations")
    def conversations(request: Request):
        user = current_user(request)
        return {"conversations": database.list_conversations(accounts_path(request), user["id"])}

    @router.post("/api/account/conversations", status_code=201)
    def new_conversation(details: NewConversation, request: Request):
        check_origin(request)
        user = current_user(request)
        return database.create_conversation(accounts_path(request), user["id"], details.title)

    @router.get("/api/account/conversations/{conversation_id}")
    def conversation(conversation_id: int, request: Request):
        user = current_user(request)
        messages = database.conversation_messages(accounts_path(request), user["id"], conversation_id)
        if messages is None:
            raise HTTPException(404, "المحادثة دي مش موجودة.")
        return {"messages": messages}

    @router.post("/api/account/conversations/{conversation_id}/messages", status_code=201)
    def save_message(conversation_id: int, exchange: SavedExchange, request: Request):
        check_origin(request)
        user = current_user(request)
        if len(json.dumps(exchange.answer, ensure_ascii=False).encode()) > MAX_SAVED_ANSWER:
            raise HTTPException(413, "الرد أكبر من إنه يتحفظ.")
        if not database.add_message(accounts_path(request), user["id"], conversation_id,
                                    exchange.question, exchange.answer):
            raise HTTPException(404, "المحادثة دي مش موجودة.")
        return {"ok": True}

    return router
