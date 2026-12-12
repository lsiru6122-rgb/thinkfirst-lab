from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from app.config import Settings
from app.errors import AppError, error_response
from app.routes import classrooms, health, practice, problems
from app.services.access import RateLimit
from app.services.body_limit import BodyLimit
from app.services.practice import RecentResults
from app.services.runner_client import RunnerClient
from app.services.store import Store
from app.services.tutor import Tutor


async def handle_http_error(_request: Request, error: HTTPException) -> JSONResponse:
    if isinstance(error, AppError):
        return error_response(error.status_code, error.code, error.detail, error.headers)
    messages = {
        404: ("NOT_FOUND", "找不到這個 API 路徑。"),
        405: ("METHOD_NOT_ALLOWED", "這個 API 路徑不支援此方法。"),
    }
    code, message = messages.get(error.status_code, ("REQUEST_FAILED", "無法處理這項請求。"))
    return error_response(error.status_code, code, message, error.headers)


async def handle_validation_error(
    _request: Request, _error: RequestValidationError
) -> JSONResponse:
    return error_response(400, "INVALID_INPUT", "請檢查輸入欄位。")


def create_app(settings: Settings) -> FastAPI:
    store = Store(settings.database)
    tutor = Tutor(store, settings)

    @asynccontextmanager
    async def lifespan(_app):
        store.initialize(settings.class_id)
        try:
            yield
        finally:
            if tutor.gate.connection is not None:
                tutor.gate.connection.close()

    web = FastAPI(title="ThinkFirst Lab API", version="0.4.0", lifespan=lifespan)
    web.state.settings = settings
    web.state.store = store
    web.state.runner = RunnerClient(settings)
    web.state.rates = RateLimit(settings.requests_per_minute)
    web.state.results = RecentResults()
    web.state.tutor = tutor
    web.include_router(health.router)
    web.include_router(problems.router)
    web.include_router(practice.router)
    web.include_router(classrooms.router)
    web.add_exception_handler(HTTPException, handle_http_error)
    web.add_exception_handler(RequestValidationError, handle_validation_error)
    web.add_middleware(BodyLimit)
    web.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["X-Request-ID", "Retry-After"],
        allow_credentials=False,
    )
    return web


app = create_app(Settings.load())
