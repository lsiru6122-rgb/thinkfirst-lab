import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

PROJECT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    database: Path
    runner_url: str = ""
    runner_token: str = ""
    teacher_key: str = ""
    class_id: str = "local"
    allowed_origins: tuple[str, ...] = ()
    requests_per_minute: int = 12
    redis_url: str = ""
    tutor_ai_url: str = ""
    tutor_ai_model: str = ""
    tutor_ai_key: str = field(default="", repr=False)
    tutor_ai_token_field: str = "max_tokens"

    @classmethod
    def load(cls) -> "Settings":
        env = {**dotenv_values(PROJECT / ".env"), **os.environ}
        origins = tuple(
            value.strip() for value in (env.get("THINKFIRST_CORS_ORIGINS") or "").split(",")
            if value.strip()
        )
        for origin in origins:
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in {"http", "https"} or not parsed.hostname
                or parsed.path or parsed.query or parsed.fragment or parsed.username
                or "*" in origin
            ):
                raise ValueError("THINKFIRST_CORS_ORIGINS must contain exact HTTP origins")
        key = env.get("THINKFIRST_TEACHER_KEY") or ""
        if key and len(key) < 32:
            raise ValueError("THINKFIRST_TEACHER_KEY must contain at least 32 characters")
        rate = int(env.get("THINKFIRST_REQUESTS_PER_MINUTE") or 12)
        if not 1 <= rate <= 120:
            raise ValueError("THINKFIRST_REQUESTS_PER_MINUTE must be between 1 and 120")
        ai_url = ""
        ai_key = ""
        token_field = env.get("THINKFIRST_TUTOR_AI_TOKEN_FIELD") or "max_tokens"
        if env.get("THINKFIRST_TUTOR_AI_ENABLED") == "1":
            ai_url = env.get("THINKFIRST_TUTOR_AI_URL") or ""
            parsed = urlsplit(ai_url)
            ai_key = env.get("THINKFIRST_TUTOR_AI_KEY") or ""
            key_file = env.get("THINKFIRST_TUTOR_AI_KEY_FILE") or ""
            if key_file:
                if ai_key:
                    raise ValueError("Configure one tutor credential source")
                try:
                    ai_key = Path(key_file).read_text(encoding="utf-8").strip()
                except (OSError, UnicodeError):
                    raise ValueError("The configured tutor credential file is unavailable") from None
            if (
                parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
                or parsed.password is not None or parsed.query or parsed.fragment
                or not ai_key or not env.get("THINKFIRST_TUTOR_AI_MODEL")
            ):
                raise ValueError("The enabled tutor provider requires an HTTPS endpoint, model and server-side key")
            if token_field not in {"max_tokens", "max_completion_tokens"}:
                raise ValueError("THINKFIRST_TUTOR_AI_TOKEN_FIELD is invalid")
        return cls(
            database=Path(env.get("THINKFIRST_DATABASE") or PROJECT / ".data" / "thinkfirst.sqlite3"),
            runner_url=(env.get("THINKFIRST_RUNNER_URL") or "").rstrip("/"),
            runner_token=env.get("THINKFIRST_RUNNER_TOKEN") or "",
            teacher_key=key,
            class_id=env.get("THINKFIRST_CLASS_ID") or "local",
            allowed_origins=origins,
            requests_per_minute=rate,
            redis_url=env.get("THINKFIRST_REDIS_URL") or "",
            tutor_ai_url=ai_url,
            tutor_ai_model=env.get("THINKFIRST_TUTOR_AI_MODEL") or "",
            tutor_ai_key=ai_key,
            tutor_ai_token_field=token_field,
        )
