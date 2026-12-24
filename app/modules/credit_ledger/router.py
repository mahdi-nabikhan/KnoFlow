from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_current_tenant_id, get_tenant_db
from app.modules.credit_ledger import service
from app.modules.credit_ledger.exceptions import (
    IdempotencyKeyConflictError,
    InsufficientCreditsError,
    WalletNotFoundError,
)
from app.modules.credit_ledger.schemas import (
    CreditTransactionRequest,
    LedgerEntryResponse,
    TransactionResult,
    WalletResponse,
)

router = APIRouter(prefix="/api/v1/credits", tags=["credit-ledger"])

IdempotencyKeyHeader = Annotated[
    str,
    Header(alias="Idempotency-Key", min_length=1, max_length=128),
]


@router.get("/wallet", response_model=WalletResponse)
async def get_wallet_endpoint(
    tenant_id: Annotated[UUID, Depends(get_current_tenant_id)],
    session: Annotated[AsyncSession, Depends(get_tenant_db)],
) -> WalletResponse:
    try:
        wallet = await service.get_wallet(session, tenant_id)
    except WalletNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Wallet not found for this tenant.",
        ) from exc
    return WalletResponse.model_validate(wallet)


@router.post(
    "/credit",
    response_model=TransactionResult,
    status_code=status.HTTP_201_CREATED,
)
async def credit_wallet_endpoint(
    payload: CreditTransactionRequest,
    response: Response,
    idempotency_key: IdempotencyKeyHeader,
    tenant_id: Annotated[UUID, Depends(get_current_tenant_id)],
    session: Annotated[AsyncSession, Depends(get_tenant_db)],
) -> TransactionResult:
    try:
        result = await service.credit_wallet(
            session,
            tenant_id=tenant_id,
            amount=payload.amount,
            idempotency_key=idempotency_key,
            reference_type=payload.reference_type,
            reference_id=payload.reference_id,
            metadata_json=payload.metadata_json,
        )
    except IdempotencyKeyConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    if result.idempotent_replay:
        response.status_code = status.HTTP_200_OK
    return result


@router.post(
    "/debit",
    response_model=TransactionResult,
    status_code=status.HTTP_201_CREATED,
)
async def debit_wallet_endpoint(
    payload: CreditTransactionRequest,
    response: Response,
    idempotency_key: IdempotencyKeyHeader,
    tenant_id: Annotated[UUID, Depends(get_current_tenant_id)],
    session: Annotated[AsyncSession, Depends(get_tenant_db)],
) -> TransactionResult:
    try:
        result = await service.debit_wallet(
            session,
            tenant_id=tenant_id,
            amount=payload.amount,
            idempotency_key=idempotency_key,
            reference_type=payload.reference_type,
            reference_id=payload.reference_id,
            metadata_json=payload.metadata_json,
        )
    except WalletNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Wallet not found for this tenant.",
        ) from exc
    except InsufficientCreditsError as exc:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=str(exc),
        ) from exc
    except IdempotencyKeyConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    if result.idempotent_replay:
        response.status_code = status.HTTP_200_OK
    return result


@router.post(
    "/refund",
    response_model=TransactionResult,
    status_code=status.HTTP_201_CREATED,
)
async def refund_wallet_endpoint(
    payload: CreditTransactionRequest,
    response: Response,
    idempotency_key: IdempotencyKeyHeader,
    tenant_id: Annotated[UUID, Depends(get_current_tenant_id)],
    session: Annotated[AsyncSession, Depends(get_tenant_db)],
) -> TransactionResult:
    try:
        result = await service.refund_wallet(
            session,
            tenant_id=tenant_id,
            amount=payload.amount,
            idempotency_key=idempotency_key,
            reference_type=payload.reference_type,
            reference_id=payload.reference_id,
            metadata_json=payload.metadata_json,
        )
    except IdempotencyKeyConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    if result.idempotent_replay:
        response.status_code = status.HTTP_200_OK
    return result


@router.get("/entries", response_model=list[LedgerEntryResponse])
async def list_entries_endpoint(
    tenant_id: Annotated[UUID, Depends(get_current_tenant_id)],
    session: Annotated[AsyncSession, Depends(get_tenant_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[LedgerEntryResponse]:
    entries = await service.list_ledger_entries(
        session,
        tenant_id=tenant_id,
        limit=limit,
        offset=offset,
    )
    return [LedgerEntryResponse.model_validate(entry) for entry in entries]
