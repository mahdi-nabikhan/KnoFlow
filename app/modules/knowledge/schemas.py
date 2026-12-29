from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.knowledge.models import DocumentStatus


class KnowledgeBaseCreate(BaseModel):
    name: str = Field(min_length=2, max_length=128)
    description: str | None = Field(default=None, max_length=2000)


class KnowledgeBaseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    created_by: UUID | None
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    knowledge_base_id: UUID
    uploaded_by: UUID | None
    filename: str
    content_type: str
    size_bytes: int
    sha256_hash: str
    status: DocumentStatus
    error_message: str | None
    created_at: datetime
    updated_at: datetime
