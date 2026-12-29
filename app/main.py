from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, status
from fastapi.responses import ORJSONResponse
from sqlalchemy import text

from app.core.config import settings
from app.core.database import engine
from app.core.logging import get_logger, setup_logging
from app.core.middleware import RequestContextMiddleware
from app.modules.credit_ledger.router import router as credit_ledger_router
from app.modules.identity.router import router as identity_router
from app.modules.knowledge.router import router as knowledge_router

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
        await engine.dispose()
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

    @app.get("/health/ready", tags=["System"])
    async def readiness() -> ORJSONResponse:
        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return ORJSONResponse(
                status_code=status.HTTP_200_OK,
                content={"status": "ready", "database": "connected"},
            )
        except Exception:
            logger.exception("readiness_check_failed")
            return ORJSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"status": "not_ready", "database": "disconnected"},
            )

    app.include_router(credit_ledger_router)
    app.include_router(identity_router)
    app.include_router(knowledge_router, prefix="/api/v1")
    return app


app = create_app()
