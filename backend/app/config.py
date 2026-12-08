import os
from dataclasses import dataclass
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
        return cls(
            database=Path(env.get("THINKFIRST_DATABASE") or PROJECT / ".data" / "thinkfirst.sqlite3"),
            runner_url=(env.get("THINKFIRST_RUNNER_URL") or "").rstrip("/"),
            runner_token=env.get("THINKFIRST_RUNNER_TOKEN") or "",
            teacher_key=key,
            class_id=env.get("THINKFIRST_CLASS_ID") or "local",
            allowed_origins=origins,
            requests_per_minute=rate,
        )
