import asyncio

import httpx

from tests.conftest import create_authenticated_tenant

BASE_URL = "/api/v1/credits"


async def test_concurrent_debits_prevent_negative_balance(client: httpx.AsyncClient):
    ctx = await create_authenticated_tenant(client, prefix="debit")
    auth_headers = ctx["headers"]

    init_res = await client.post(
        f"{BASE_URL}/credit",
        headers={**auth_headers, "Idempotency-Key": "init-topup"},
        json={"amount": 1000, "reference_type": "test_init"},
    )
    assert init_res.status_code == 201
    assert init_res.json()["wallet"]["balance"] == 1000

    async def send_debit(i: int) -> httpx.Response:
        return await client.post(
            f"{BASE_URL}/debit",
            headers={**auth_headers, "Idempotency-Key": f"debit-{i}"},
            json={"amount": 100, "reference_type": "concurrent_test"},
        )

    responses = await asyncio.gather(*(send_debit(i) for i in range(20)))

    status_codes = [r.status_code for r in responses]
    assert status_codes.count(201) == 10
    assert status_codes.count(402) == 10

    wallet_res = await client.get(f"{BASE_URL}/wallet", headers=auth_headers)
    assert wallet_res.status_code == 200
    assert wallet_res.json()["balance"] == 0

    entries_res = await client.get(f"{BASE_URL}/entries", headers=auth_headers)
    assert entries_res.status_code == 200
    assert len(entries_res.json()) == 11


async def test_concurrent_same_idempotency_key_executes_once(
    client: httpx.AsyncClient,
):
    ctx = await create_authenticated_tenant(client, prefix="idem")
    auth_headers = ctx["headers"]

    async def send_same_credit() -> httpx.Response:
        return await client.post(
            f"{BASE_URL}/credit",
            headers={**auth_headers, "Idempotency-Key": "same-key-001"},
            json={"amount": 500, "reference_type": "retry_storm"},
        )

    responses = await asyncio.gather(*(send_same_credit() for _ in range(10)))

    status_codes = [r.status_code for r in responses]
    replays = [r.json()["idempotent_replay"] for r in responses]

    assert status_codes.count(201) == 1
    assert status_codes.count(200) == 9
    assert replays.count(False) == 1
    assert replays.count(True) == 9

    wallet_res = await client.get(f"{BASE_URL}/wallet", headers=auth_headers)
    assert wallet_res.json()["balance"] == 500


async def test_idempotency_key_conflict_returns_409(client: httpx.AsyncClient):
    ctx = await create_authenticated_tenant(client, prefix="conflict")
    auth_headers = ctx["headers"]

    first = await client.post(
        f"{BASE_URL}/credit",
        headers={**auth_headers, "Idempotency-Key": "conflict-key"},
        json={"amount": 200},
    )
    assert first.status_code == 201

    conflict = await client.post(
        f"{BASE_URL}/credit",
        headers={**auth_headers, "Idempotency-Key": "conflict-key"},
        json={"amount": 999},
    )
    assert conflict.status_code == 409


async def test_rls_isolation_between_tenants(client: httpx.AsyncClient):
    tenant_a = await create_authenticated_tenant(client, prefix="tenant-a")
    tenant_b = await create_authenticated_tenant(client, prefix="tenant-b")

    res = await client.post(
        f"{BASE_URL}/credit",
        headers={**tenant_a["headers"], "Idempotency-Key": "a-topup"},
        json={"amount": 750},
    )
    assert res.status_code == 201

    wallet_b = await client.get(
        f"{BASE_URL}/wallet",
        headers=tenant_b["headers"],
    )
    assert wallet_b.status_code == 404

    entries_b = await client.get(
        f"{BASE_URL}/entries",
        headers=tenant_b["headers"],
    )
    assert entries_b.status_code == 200
    assert entries_b.json() == []

    debit_b = await client.post(
        f"{BASE_URL}/debit",
        headers={**tenant_b["headers"], "Idempotency-Key": "b-debit"},
        json={"amount": 100},
    )
    assert debit_b.status_code == 404


async def test_credit_ledger_requires_authentication(client: httpx.AsyncClient):
    resp = await client.get(f"{BASE_URL}/wallet")
    assert resp.status_code in (401, 403)
