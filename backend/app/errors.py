from collections.abc import Mapping
from uuid import uuid4

from starlette.responses import JSONResponse


def error_response(
    status: int, code: str, message: str, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    request_id = str(uuid4())
    return JSONResponse(
        {"code": code, "message": message, "request_id": request_id},
        status_code=status,
        headers={**(headers or {}), "X-Request-ID": request_id},
    )
