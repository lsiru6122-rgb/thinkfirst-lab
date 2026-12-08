from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def open_client(tmp_path):
    @asynccontextmanager
    async def client_factory(**settings) -> AsyncIterator[AsyncClient]:
        app = create_app(Settings(database=tmp_path / "tests.sqlite3", **settings))
        async with app.router.lifespan_context(app):
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as api:
                yield api

    return client_factory


@pytest.fixture
async def client(open_client) -> AsyncIterator[AsyncClient]:
    async with open_client() as api:
        yield api
