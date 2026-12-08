from collections.abc import Mapping
from uuid import uuid4

from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse


class AppError(HTTPException):
    def __init__(self, status: int, code: str, message: str, headers: dict[str, str] | None = None):
        super().__init__(status, detail=message, headers=headers)
        self.code = code


def error_response(
    status: int, code: str, message: str, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    request_id = str(uuid4())
    return JSONResponse(
        {"code": code, "message": message, "request_id": request_id},
        status_code=status,
        headers={**(headers or {}), "X-Request-ID": request_id},
    )
