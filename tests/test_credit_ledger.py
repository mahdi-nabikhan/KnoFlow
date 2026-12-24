import asyncio
from uuid import uuid4

import httpx
import pytest

from app.core.database import engine
from app.main import app

BASE_URL = "/api/v1/credits"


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


async def test_concurrent_debits_prevent_negative_balance(client: httpx.AsyncClient):
    tenant_id = str(uuid4())

    # 1. شارژ اولیه 1000 اعتبار
    init_res = await client.post(
        f"{BASE_URL}/credit",
        headers={"X-Tenant-ID": tenant_id, "Idempotency-Key": "init-topup"},
        json={"amount": 1000, "reference_type": "test_init"},
    )
    assert init_res.status_code == 201
    assert init_res.json()["wallet"]["balance"] == 1000

    # 2. ارسال هم‌زمان 20 درخواست کسر 100 تایی (مجموع 2000 روی موجودی 1000)
    async def send_debit(i: int) -> httpx.Response:
        return await client.post(
            f"{BASE_URL}/debit",
            headers={"X-Tenant-ID": tenant_id, "Idempotency-Key": f"debit-{i}"},
            json={"amount": 100, "reference_type": "concurrent_test"},
        )

    responses = await asyncio.gather(*(send_debit(i) for i in range(20)))

    status_codes = [r.status_code for r in responses]
    assert status_codes.count(201) == 10
    assert status_codes.count(402) == 10

    # 3. موجودی نهایی باید دقیقاً 0 باشد و دقیقاً 11 ردیف در دفتر کل ثبت شده باشد
    wallet_res = await client.get(
        f"{BASE_URL}/wallet",
        headers={"X-Tenant-ID": tenant_id},
    )
    assert wallet_res.status_code == 200
    assert wallet_res.json()["balance"] == 0

    entries_res = await client.get(
        f"{BASE_URL}/entries",
        headers={"X-Tenant-ID": tenant_id},
    )
    assert entries_res.status_code == 200
    assert len(entries_res.json()) == 11


async def test_concurrent_same_idempotency_key_executes_once(
    client: httpx.AsyncClient,
):
    tenant_id = str(uuid4())

    async def send_same_credit() -> httpx.Response:
        return await client.post(
            f"{BASE_URL}/credit",
            headers={"X-Tenant-ID": tenant_id, "Idempotency-Key": "same-key-001"},
            json={"amount": 500, "reference_type": "retry_storm"},
        )

    responses = await asyncio.gather(*(send_same_credit() for _ in range(10)))

    status_codes = [r.status_code for r in responses]
    replays = [r.json()["idempotent_replay"] for r in responses]

    assert status_codes.count(201) == 1
    assert status_codes.count(200) == 9
    assert replays.count(False) == 1
    assert replays.count(True) == 9

    wallet_res = await client.get(
        f"{BASE_URL}/wallet",
        headers={"X-Tenant-ID": tenant_id},
    )
    assert wallet_res.json()["balance"] == 500


async def test_idempotency_key_conflict_returns_409(client: httpx.AsyncClient):
    tenant_id = str(uuid4())

    first = await client.post(
        f"{BASE_URL}/credit",
        headers={"X-Tenant-ID": tenant_id, "Idempotency-Key": "conflict-key"},
        json={"amount": 200},
    )
    assert first.status_code == 201

    conflict = await client.post(
        f"{BASE_URL}/credit",
        headers={"X-Tenant-ID": tenant_id, "Idempotency-Key": "conflict-key"},
        json={"amount": 999},
    )
    assert conflict.status_code == 409


async def test_rls_isolation_between_tenants(client: httpx.AsyncClient):
    tenant_a = str(uuid4())
    tenant_b = str(uuid4())

    res = await client.post(
        f"{BASE_URL}/credit",
        headers={"X-Tenant-ID": tenant_a, "Idempotency-Key": "a-topup"},
        json={"amount": 750},
    )
    assert res.status_code == 201

    # مستأجر B نباید هیچ اثری از داده‌های مستأجر A ببیند
    wallet_b = await client.get(
        f"{BASE_URL}/wallet",
        headers={"X-Tenant-ID": tenant_b},
    )
    assert wallet_b.status_code == 404

    entries_b = await client.get(
        f"{BASE_URL}/entries",
        headers={"X-Tenant-ID": tenant_b},
    )
    assert entries_b.status_code == 200
    assert entries_b.json() == []

    debit_b = await client.post(
        f"{BASE_URL}/debit",
        headers={"X-Tenant-ID": tenant_b, "Idempotency-Key": "b-debit"},
        json={"amount": 100},
    )
    assert debit_b.status_code == 404
