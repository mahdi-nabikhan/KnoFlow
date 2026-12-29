from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.modules.identity.dependencies import (
    CurrentAuth,
    TenantDbSession,
    require_roles,
)
from app.modules.identity.models import UserRole
from app.modules.knowledge import service
from app.modules.knowledge.exceptions import (
    DocumentNotFoundError,
    DuplicateDocumentError,
    EmptyFileError,
    FileTooLargeError,
    InvalidFileTypeError,
    KnowledgeBaseAlreadyExistsError,
    KnowledgeBaseNotFoundError,
)
from app.modules.knowledge.schemas import (
    DocumentRead,
    KnowledgeBaseCreate,
    KnowledgeBaseRead,
)
from app.modules.knowledge.storage import StorageBackend, get_storage_backend

router = APIRouter(prefix="/knowledge-bases", tags=["Knowledge"])
StorageDep = Annotated[StorageBackend, Depends(get_storage_backend)]


@router.post("", response_model=KnowledgeBaseRead, status_code=status.HTTP_201_CREATED)
async def create_knowledge_base_endpoint(
    payload: KnowledgeBaseCreate,
    auth: CurrentAuth,
    session: TenantDbSession,
) -> KnowledgeBaseRead:
    try:
        kb = await service.create_knowledge_base(
            session=session,
            tenant_id=auth.tenant_id,
            user_id=auth.user_id,
            data=payload,
        )
        return KnowledgeBaseRead.model_validate(kb)
    except KnowledgeBaseAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc


@router.get("", response_model=list[KnowledgeBaseRead], status_code=status.HTTP_200_OK)
async def list_knowledge_bases_endpoint(
    session: TenantDbSession,
) -> list[KnowledgeBaseRead]:
    kbs = await service.list_knowledge_bases(session)
    return [KnowledgeBaseRead.model_validate(kb) for kb in kbs]


@router.get(
    "/{kb_id}",
    response_model=KnowledgeBaseRead,
    status_code=status.HTTP_200_OK,
)
async def get_knowledge_base_endpoint(
    kb_id: UUID,
    session: TenantDbSession,
) -> KnowledgeBaseRead:
    try:
        kb = await service.get_knowledge_base(session=session, kb_id=kb_id)
        return KnowledgeBaseRead.model_validate(kb)
    except KnowledgeBaseNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc


@router.post(
    "/{kb_id}/documents",
    response_model=DocumentRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document_endpoint(
    kb_id: UUID,
    auth: CurrentAuth,
    session: TenantDbSession,
    storage: StorageDep,
    file: Annotated[UploadFile, File()],
) -> DocumentRead:
    data = await file.read()
    try:
        doc = await service.upload_document(
            session,
            storage,
            tenant_id=auth.tenant_id,
            user_id=auth.user_id,
            kb_id=kb_id,
            filename=file.filename or "untitled",
            content_type=file.content_type or "",
            data=data,
        )
        return DocumentRead.model_validate(doc)
    except KnowledgeBaseNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except DuplicateDocumentError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except EmptyFileError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except FileTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(exc),
        ) from exc
    except InvalidFileTypeError as exc:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=str(exc),
        ) from exc


@router.get(
    "/{kb_id}/documents",
    response_model=list[DocumentRead],
    status_code=status.HTTP_200_OK,
)
async def list_documents_endpoint(
    kb_id: UUID,
    session: TenantDbSession,
) -> list[DocumentRead]:
    try:
        docs = await service.list_documents(session, kb_id=kb_id)
        return [DocumentRead.model_validate(doc) for doc in docs]
    except KnowledgeBaseNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.delete(
    "/{kb_id}/documents/{doc_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(UserRole.OWNER, UserRole.ADMIN))],
)
async def delete_document_endpoint(
    kb_id: UUID,
    doc_id: UUID,
    session: TenantDbSession,
    storage: StorageDep,
) -> None:
    try:
        await service.delete_document(
            session,
            storage,
            kb_id=kb_id,
            doc_id=doc_id,
        )
    except DocumentNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
