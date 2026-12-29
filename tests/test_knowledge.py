from pathlib import Path

import httpx
import pytest

from app.core.config import settings
from tests.conftest import create_authenticated_tenant

BASE_URL = "/api/v1/knowledge-bases"


@pytest.fixture(autouse=True)
def isolated_storage_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(settings, "STORAGE_LOCAL_DIR", str(tmp_path))
    return tmp_path


async def test_create_and_list_knowledge_bases_and_duplicate_409(
    client: httpx.AsyncClient,
) -> None:
    ctx = await create_authenticated_tenant(client, prefix="kb")

    create_res = await client.post(
        BASE_URL,
        headers=ctx["headers"],
        json={"name": "Engineering Docs", "description": "Internal RFCs"},
    )
    assert create_res.status_code == 201, create_res.text
    kb = create_res.json()
    assert kb["name"] == "Engineering Docs"
    assert kb["tenant_id"] == ctx["tenant_id"]

    # نام تکراری در یک Tenant باید 409 بدهد
    dup_res = await client.post(
        BASE_URL,
        headers=ctx["headers"],
        json={"name": "Engineering Docs"},
    )
    assert dup_res.status_code == 409

    list_res = await client.get(BASE_URL, headers=ctx["headers"])
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1
    assert list_res.json()[0]["id"] == kb["id"]


async def test_document_upload_deduplication_and_delete(
    client: httpx.AsyncClient,
    isolated_storage_dir: Path,
) -> None:
    ctx = await create_authenticated_tenant(client, prefix="doc")
    kb_res = await client.post(
        BASE_URL,
        headers=ctx["headers"],
        json={"name": "Product Specs"},
    )
    kb_id = kb_res.json()["id"]

    content = b"# KnoFlow Architecture\nMulti-tenant RLS enabled."
    upload_res = await client.post(
        f"{BASE_URL}/{kb_id}/documents",
        headers=ctx["headers"],
        files={"file": ("arch.md", content, "text/markdown")},
    )
    assert upload_res.status_code == 201, upload_res.text
    doc = upload_res.json()
    assert doc["filename"] == "arch.md"
    assert doc["status"] == "PENDING"
    assert doc["size_bytes"] == len(content)

    stored_files = list(isolated_storage_dir.rglob("*.md"))
    assert len(stored_files) == 1

    dup_upload = await client.post(
        f"{BASE_URL}/{kb_id}/documents",
        headers=ctx["headers"],
        files={"file": ("renamed-copy.md", content, "text/markdown")},
    )
    assert dup_upload.status_code == 409

    list_res = await client.get(
        f"{BASE_URL}/{kb_id}/documents",
        headers=ctx["headers"],
    )
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    del_res = await client.delete(
        f"{BASE_URL}/{kb_id}/documents/{doc['id']}",
        headers=ctx["headers"],
    )
    assert del_res.status_code == 204

    assert list(isolated_storage_dir.rglob("*.md")) == []
    after_del = await client.get(
        f"{BASE_URL}/{kb_id}/documents",
        headers=ctx["headers"],
    )
    assert after_del.json() == []


async def test_document_upload_validation_errors(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ctx = await create_authenticated_tenant(client, prefix="val")
    kb_id = (
        await client.post(
            BASE_URL,
            headers=ctx["headers"],
            json={"name": "Validation KB"},
        )
    ).json()["id"]

    empty_res = await client.post(
        f"{BASE_URL}/{kb_id}/documents",
        headers=ctx["headers"],
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert empty_res.status_code == 400

    bad_type_res = await client.post(
        f"{BASE_URL}/{kb_id}/documents",
        headers=ctx["headers"],
        files={"file": ("script.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_type_res.status_code == 415

    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_MB", 1)
    too_large = await client.post(
        f"{BASE_URL}/{kb_id}/documents",
        headers=ctx["headers"],
        files={"file": ("huge.txt", b"a" * (1024 * 1024 + 1), "text/plain")},
    )
    assert too_large.status_code == 413


async def test_knowledge_rls_isolation_between_tenants(
    client: httpx.AsyncClient,
) -> None:
    tenant_a = await create_authenticated_tenant(client, prefix="kb-a")
    tenant_b = await create_authenticated_tenant(client, prefix="kb-b")

    kb_a = (
        await client.post(
            BASE_URL,
            headers=tenant_a["headers"],
            json={"name": "Secret KB"},
        )
    ).json()

    doc_a = (
        await client.post(
            f"{BASE_URL}/{kb_a['id']}/documents",
            headers=tenant_a["headers"],
            files={"file": ("secret.txt", b"top secret", "text/plain")},
        )
    ).json()

    list_b = await client.get(BASE_URL, headers=tenant_b["headers"])
    assert list_b.status_code == 200
    assert list_b.json() == []

    get_b = await client.get(f"{BASE_URL}/{kb_a['id']}", headers=tenant_b["headers"])
    assert get_b.status_code == 404

    docs_b = await client.get(
        f"{BASE_URL}/{kb_a['id']}/documents",
        headers=tenant_b["headers"],
    )
    assert docs_b.status_code == 404

    upload_b = await client.post(
        f"{BASE_URL}/{kb_a['id']}/documents",
        headers=tenant_b["headers"],
        files={"file": ("inject.txt", b"hello", "text/plain")},
    )
    assert upload_b.status_code == 404

    del_b = await client.delete(
        f"{BASE_URL}/{kb_a['id']}/documents/{doc_a['id']}",
        headers=tenant_b["headers"],
    )
    assert del_b.status_code == 404
