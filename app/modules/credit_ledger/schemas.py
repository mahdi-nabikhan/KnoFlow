from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.credit_ledger.models import LedgerEntryType


class CreditTransactionRequest(BaseModel):
    amount: int = Field(gt=0, description="مقدار اعتبار (عدد صحیح مثبت)")
    reference_type: str | None = Field(default=None, max_length=64)
    reference_id: str | None = Field(default=None, max_length=128)
    metadata_json: dict[str, Any] | None = Field(default=None)


class WalletResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    balance: int
    version: int
    created_at: datetime
    updated_at: datetime


class LedgerEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    wallet_id: UUID
    entry_type: LedgerEntryType
    amount: int
    balance_after: int
    idempotency_key: str
    reference_type: str | None
    reference_id: str | None
    metadata_json: dict[str, Any] | None
    created_at: datetime


class TransactionResult(BaseModel):
    wallet: WalletResponse
    entry: LedgerEntryResponse
    idempotent_replay: bool = False
