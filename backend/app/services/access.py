import hmac
import time
from collections import deque
from threading import Lock

from fastapi import Request

from app.errors import AppError
from app.services.store import Actor


def current_actor(request: Request, role: str) -> Actor:
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    actor = None
    if scheme.lower() == "bearer" and 40 <= len(token) <= 60 and token.isascii():
        actor = request.app.state.store.authenticate(token)
    if actor is None:
        raise AppError(401, "UNAUTHENTICATED", "請先建立登入階段。", {"WWW-Authenticate": "Bearer"})
    if actor.role != role:
        raise AppError(403, "FORBIDDEN", "目前的角色沒有此操作權限。")
    return actor


def check_teacher_key(expected: str, supplied: str):
    if not expected or not hmac.compare_digest(expected.encode(), supplied.encode()):
        raise AppError(403, "TEACHER_FORBIDDEN", "目前無法以此憑證登入教師端。")


class RateLimit:
    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self.events: dict[str, deque] = {}
        self.lock = Lock()

    def check(self, key: str, limit: int | None = None):
        now = time.monotonic()
        with self.lock:
            if len(self.events) >= 4096:
                self.events = {k: values for k, values in self.events.items() if values[-1] > now - 60}
                if len(self.events) >= 4096 and key not in self.events:
                    self.reject()
            history = self.events.setdefault(key, deque())
            while history and history[0] <= now - 60:
                history.popleft()
            if len(history) >= (limit or self.per_minute):
                self.reject()
            history.append(now)

    @staticmethod
    def reject():
        raise AppError(429, "RATE_LIMITED", "操作太頻繁，請稍候再試。", {"Retry-After": "60"})
