import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values


REPO = Path(__file__).resolve().parents[2]
DEFAULT_CACHE = REPO / ".local" / "rag"
DEFAULT_ACCOUNTS = REPO / ".local" / "accounts.sqlite"


@dataclass(frozen=True)
class Settings:
    cache: Path = DEFAULT_CACHE
    require_login: bool = False
    accounts: Path = DEFAULT_ACCOUNTS
    api_key: str = field(default="", repr=False)
    model: str = "gemini-3.5-flash-lite"
    provider: str = "gemini"
    semantic_planner: bool = False
    planner_model: str | None = None
    ollama_url: str = "http://127.0.0.1:11434"
    web_search: str = "off"
    ollama_search_key: str = field(default="", repr=False)

    @classmethod
    def load(cls) -> "Settings":
        local = dotenv_values(REPO / ".local" / "rag.env", interpolate=False)

        def option(name: str, default: str = "") -> str:
            return (os.environ.get(name) or local.get(name) or default).strip()

        provider = option("RAG_PROVIDER", cls.provider).lower()
        cache = REPO / option("RAG_CACHE_DIR", str(DEFAULT_CACHE))
        require_login = option("RAG_REQUIRE_LOGIN", "1") == "1"
        accounts = REPO / option("RAG_ACCOUNTS_DB", str(DEFAULT_ACCOUNTS))
        if provider == "ollama":
            model = option("OLLAMA_MODEL", "gemma3:4b")
            planner_model = option("OLLAMA_PLANNER_MODEL")
            planner_default = "1" if planner_model or model == "qwen3.5:9b" else "0"
            search_key = option("OLLAMA_API_KEY")
            web_search = option("RAG_WEB_SEARCH", "off").lower()
            if web_search == "auto":
                web_search = "ollama" if search_key else "exa"
            if web_search not in {"off", "ollama", "exa"}:
                raise ValueError("RAG_WEB_SEARCH must be off, auto, ollama or exa")
            if web_search == "ollama" and not search_key:
                raise ValueError("Set OLLAMA_API_KEY for Ollama web search")
            return cls(cache=cache, require_login=require_login, accounts=accounts, provider=provider, model=model,
                       semantic_planner=option("RAG_SEMANTIC_PLANNER", planner_default) == "1",
                       ollama_url=option("OLLAMA_URL", cls.ollama_url),
                       planner_model=planner_model or None, web_search=web_search,
                       ollama_search_key=search_key)
        if provider != "gemini":
            raise ValueError("RAG_PROVIDER must be gemini or ollama")
        return cls(
            cache=cache,
            require_login=require_login,
            accounts=accounts,
            semantic_planner=option("RAG_SEMANTIC_PLANNER", "0") == "1",
            api_key=option("GEMINI_API_KEY"),
            model=option("GEMINI_MODEL", cls.model),
        )
