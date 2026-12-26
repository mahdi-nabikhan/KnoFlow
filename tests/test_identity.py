from uuid import uuid4

import pytest
from httpx import AsyncClient

from tests.conftest import create_authenticated_tenant

pytestmark = pytest.mark.asyncio


async def test_register_creates_tenant_owner_and_tokens(client: AsyncClient) -> None:
    suffix = uuid4().hex[:8]
    payload = {
        "tenant_name": "Acme Corp",
        "tenant_slug": f"acme-{suffix}",
        "email": f"owner-{suffix}@acme.dev",
        "password": "StrongPassword123",
        "confirm_password": "StrongPassword123",
        "fullname": "Mahdi",
    }

    resp = await client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 201, resp.text

    data = resp.json()
    assert data["tenant"]["slug"] == f"acme-{suffix}"
    assert data["user"]["email"] == f"owner-{suffix}@acme.dev"
    assert data["user"]["role"] == "OWNER"
    assert data["tokens"]["access_token"]
    assert data["tokens"]["refresh_token"]


async def test_register_password_mismatch_returns_422(client: AsyncClient) -> None:
    suffix = uuid4().hex[:8]
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": "Mismatch Org",
            "tenant_slug": f"mismatch-{suffix}",
            "email": f"mismatch-{suffix}@acme.dev",
            "password": "StrongPassword123",
            "confirm_password": "DifferentPassword123",
            "fullname": "Test",
        },
    )
    assert resp.status_code == 422


async def test_register_duplicate_email_and_slug_return_409(
    client: AsyncClient,
) -> None:
    existing = await create_authenticated_tenant(client, prefix="dup")
    suffix = uuid4().hex[:8]

    resp_email = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": "Another Org",
            "tenant_slug": f"another-{suffix}",
            "email": existing["email"],
            "password": "StrongPassword123",
            "confirm_password": "StrongPassword123",
            "fullname": "Another",
        },
    )
    assert resp_email.status_code == 409

    resp_slug = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": "Another Org",
            "tenant_slug": existing["tenant_slug"],
            "email": f"fresh-{suffix}@acme.dev",
            "password": "StrongPassword123",
            "confirm_password": "StrongPassword123",
            "fullname": "Another",
        },
    )
    assert resp_slug.status_code == 409


async def test_login_success_and_invalid_credentials(client: AsyncClient) -> None:
    ctx = await create_authenticated_tenant(client, prefix="login")

    ok_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": ctx["email"], "password": ctx["password"]},
    )
    assert ok_resp.status_code == 200, ok_resp.text
    assert ok_resp.json()["access_token"]

    bad_pass = await client.post(
        "/api/v1/auth/login",
        json={"email": ctx["email"], "password": "WrongPassword999"},
    )
    assert bad_pass.status_code == 401

    bad_email = await client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@knoflow.dev", "password": "StrongPassword123"},
    )
    assert bad_email.status_code == 401


async def test_me_endpoint_auth_checks(client: AsyncClient) -> None:
    ctx = await create_authenticated_tenant(client, prefix="me")

    no_auth = await client.get("/api/v1/auth/me")
    assert no_auth.status_code in (401, 403)

    bad_auth = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer invalid.jwt.token"},
    )
    assert bad_auth.status_code == 401

    # ارسال refresh_token به جای access_token باید رد شود
    wrong_type = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {ctx['refresh_token']}"},
    )
    assert wrong_type.status_code == 401

    # توکن معتبر
    ok_resp = await client.get("/api/v1/auth/me", headers=ctx["headers"])
    assert ok_resp.status_code == 200, ok_resp.text
    assert ok_resp.json()["id"] == ctx["user_id"]
    assert ok_resp.json()["email"] == ctx["email"]


async def test_refresh_token_flow(client: AsyncClient) -> None:
    ctx = await create_authenticated_tenant(client, prefix="refresh")

    ok_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": ctx["refresh_token"]},
    )
    assert ok_resp.status_code == 200, ok_resp.text
    new_tokens = ok_resp.json()
    assert new_tokens["access_token"]
    assert new_tokens["refresh_token"]

    wrong_type = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": ctx["access_token"]},
    )
    assert wrong_type.status_code == 401
