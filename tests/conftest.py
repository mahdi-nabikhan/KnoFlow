from uuid import uuid4

import httpx
import pytest

from app.core.database import engine
from app.main import app


@pytest.fixture(scope="session", autouse=True)
async def dispose_engine_after_tests():
    yield
    await engine.dispose()


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://testserver",
    ) as ac:
        yield ac


async def create_authenticated_tenant(
    client: httpx.AsyncClient,
    *,
    prefix: str = "tenant",
    password: str = "StrongPassword123",
) -> dict:
    suffix = uuid4().hex[:8]
    payload = {
        "tenant_name": f"{prefix.title()} Workspace {suffix}",
        "tenant_slug": f"{prefix}-{suffix}",
        "email": f"{prefix}-{suffix}@knoflow.dev",
        "password": password,
        "confirm_password": password,
        "fullname": f"{prefix.title()} Owner",
    }
    resp = await client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 201, resp.text
    body = resp.json()

    return {
        "email": payload["email"],
        "password": password,
        "tenant_id": body["tenant"]["id"],
        "tenant_slug": body["tenant"]["slug"],
        "user_id": body["user"]["id"],
        "access_token": body["tokens"]["access_token"],
        "refresh_token": body["tokens"]["refresh_token"],
        "headers": {"Authorization": f"Bearer {body['tokens']['access_token']}"},
    }
