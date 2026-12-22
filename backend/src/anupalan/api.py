"""The HTTP API. Run it with `uvicorn --factory anupalan.api:create_app`."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from psycopg_pool import ConnectionPool

from anupalan.contract import Law
from anupalan.db import create_schema, database_url
from anupalan.laws import stored_laws


def create_app(url: str | None = None) -> FastAPI:
    pool = ConnectionPool(url or database_url(), open=False)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        with pool:
            pool.wait(timeout=10)
            with pool.connection() as conn:
                create_schema(conn)
            yield

    app = FastAPI(title="Anupalan", lifespan=lifespan)

    @app.get("/api/laws", response_model_exclude_none=True)
    def get_laws() -> list[Law]:
        with pool.connection() as conn:
            return stored_laws(conn)

    return app
