from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import ORJSONResponse

from app.core.config import settings
from app.core.logging import get_logger, setup_logging
from app.core.middleware import RequestContextMiddleware

setup_logging()
logger = get_logger("knoflow.lifecycle")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logger.info(
        "application_startup",
        app_name=settings.APP_NAME,
        environment=settings.ENVIRONMENT,
    )

    try:
        yield
    finally:
        logger.info("application_shutdown_started")

        logger.info("application_shutdown_completed")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        debug=settings.DEBUG,
        default_response_class=ORJSONResponse,
        lifespan=lifespan,
    )

    app.add_middleware(RequestContextMiddleware)

    @app.get("/health/live", tags=["System"])
    async def liveness() -> dict[str, str]:
        return {"status": "alive"}

    return app


app = create_app()
