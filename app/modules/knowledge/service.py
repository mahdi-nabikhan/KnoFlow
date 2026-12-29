import hashlib
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.modules.knowledge.exceptions import (
    DocumentNotFoundError,
    DuplicateDocumentError,
    EmptyFileError,
    FileTooLargeError,
    InvalidFileTypeError,
    KnowledgeBaseAlreadyExistsError,
    KnowledgeBaseNotFoundError,
)
from app.modules.knowledge.models import Document, DocumentStatus, KnowledgeBase
from app.modules.knowledge.schemas import KnowledgeBaseCreate
from app.modules.knowledge.storage import StorageBackend

ALLOWED_EXTENTIONS: dict[str, set[str]] = {
    ".pdf": {"application/pdf"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application.octet-stream",
    },
    ".txt": {"text/plain"},
    ".md": {"text/markdown", "text/pain"},
}


async def create_knowledge_base(
    session: AsyncSession, *, tenant_id: UUID, user_id: UUID, data: KnowledgeBaseCreate
) -> KnowledgeBase:
    kb = KnowledgeBase(
        tenant_id=tenant_id,
        created_by=user_id,
        name=data.name.strip(),
        description=data.description.strip() if data.description else None,
    )
    session.add(kb)
    try:
        await session.flush()

    except IntegrityError as exc:
        raise KnowledgeBaseAlreadyExistsError(
            f"knowledge base {data.name} already exists"
        ) from exc
    await session.refresh(kb)
    return kb


async def list_knowledge_bases(session: AsyncSession) -> list[KnowledgeBase]:
    result = await session.execute(
        select(KnowledgeBase).order_by(KnowledgeBase.created_at.desc())
    )
    return list(result.scalars().all())


async def get_knowledge_base(session: AsyncSession, *, kb_id: UUID) -> KnowledgeBase:
    result = await session.execute(
        select(KnowledgeBase).where(KnowledgeBase.id == kb_id)
    )
    kb = result.scalar_one_or_none()
    if kb is None:
        raise KnowledgeBaseNotFoundError("Knowledge base not found")
    return kb


async def upload_document(
    session: AsyncSession,
    storage: StorageBackend,
    *,
    tenant_id: UUID,
    user_id: UUID,
    kb_id: UUID,
    filename: str,
    content_type: str,
    data: bytes,
) -> Document:
    await get_knowledge_base(session=session, kb_id=kb_id)
    if not data:
        raise EmptyFileError("Uploaded file is empty")

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    if len(data) > max_bytes:
        raise FileTooLargeError(
            f"file exceed maximum allowed size of  {settings.MAX_UPLOAD_SIZE_MB} MB"
        )
    safe_filename = Path(filename).name
    ext = Path(safe_filename).suffix.lower()
    allowed_mimes = ALLOWED_EXTENTIONS.get(ext)
    normalized_mimes = (content_type or "").split(";")[0].strip().lower()

    if allowed_mimes is None or (
        normalized_mimes and normalized_mimes not in allowed_mimes
    ):
        raise InvalidFileTypeError(
            f"Unsupported file type {ext} ({normalized_mimes})"
            f"Allowed {','.join(sorted(ALLOWED_EXTENTIONS))}"
        )
    sha256_hash = hashlib.sha3_256(data).hexdigest()
    doc_id = uuid4()
    storage_key = f"tenant/{tenant_id}/kb/{kb_id}/{doc_id}{ext}"

    doc = Document(
        id=doc_id,
        tenant_id=tenant_id,
        knowledge_base_id=kb_id,
        uploaded_by=user_id,
        filename=safe_filename,
        content_type=normalized_mimes or next(iter(allowed_mimes)),
        size_bytes=len(data),
        sha256_hash=sha256_hash,
        storage_key=storage_key,
        status=DocumentStatus.PENDING,
    )

    session.add(doc)

    try:
        await session.flush()
    except IntegrityError as exc:
        raise DuplicateDocumentError(
            "An identical document already exist in this knowledge base"
        ) from exc

    await storage.save(storage_key, data)
    await session.refresh(doc)
    return doc


async def list_documents(session: AsyncSession, *, kb_id: UUID) -> list[Document]:
    await get_knowledge_base(session=session, kb_id=kb_id)
    result = await session.execute(
        select(Document)
        .where(Document.knowledge_base_id == kb_id)
        .order_by(Document.created_at.desc())
    )
    return list(result.scalars().all())


async def delete_document(
    session: AsyncSession,
    storage: StorageBackend,
    *,
    kb_id: UUID,
    doc_id: UUID,
) -> None:
    result = await session.execute(
        select(Document).where(
            Document.id == doc_id,
            Document.knowledge_base_id == kb_id,
        )
    )
    doc = result.scalar_one_or_none()
    if doc is None:
        raise DocumentNotFoundError("Document not found")

    storage_key = doc.storage_key
    await session.delete(doc)
    await session.flush()
    await storage.delete(storage_key)
