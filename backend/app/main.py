from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from app.errors import error_response
from app.routes import health, problems

app = FastAPI(title="ThinkFirst Lab API", version="0.1.0")
app.include_router(health.router)
app.include_router(problems.router)


@app.exception_handler(HTTPException)
async def handle_http_error(_request: Request, error: HTTPException) -> JSONResponse:
    errors = {
        404: ("NOT_FOUND", "找不到這個 API 路徑。"),
        405: ("METHOD_NOT_ALLOWED", "這個 API 路徑不支援此方法。"),
    }
    code, message = errors.get(error.status_code, ("REQUEST_FAILED", "無法處理這項請求。"))
    return error_response(error.status_code, code, message, error.headers)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    _request: Request, _error: RequestValidationError
) -> JSONResponse:
    return error_response(400, "INVALID_INPUT", "請檢查輸入欄位。")
