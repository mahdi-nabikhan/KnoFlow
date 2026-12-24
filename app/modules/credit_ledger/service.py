from typing import Any
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.credit_ledger.exceptions import (
    IdempotencyKeyConflictError,
    InsufficientCreditsError,
    WalletNotFoundError,
)
from app.modules.credit_ledger.models import (
    CreditLedgerEntry,
    CreditWallet,
    LedgerEntryType,
)
from app.modules.credit_ledger.schemas import (
    LedgerEntryResponse,
    TransactionResult,
    WalletResponse,
)


async def ensure_wallet_exists(
    session: AsyncSession,
    tenant_id: UUID,
) -> CreditWallet:
    """ساخت امن کیف‌پول مستأجر در صورت نبودن (ضد Race Condition)."""
    stmt = (
        pg_insert(CreditWallet)
        .values(tenant_id=tenant_id, balance=0, version=1)
        .on_conflict_do_nothing(index_elements=["tenant_id"])
    )
    await session.execute(stmt)

    result = await session.execute(
        select(CreditWallet).where(CreditWallet.tenant_id == tenant_id)
    )
    return result.scalar_one()


async def get_wallet(
    session: AsyncSession,
    tenant_id: UUID,
) -> CreditWallet:
    result = await session.execute(
        select(CreditWallet).where(CreditWallet.tenant_id == tenant_id)
    )
    wallet = result.scalar_one_or_none()
    if wallet is None:
        raise WalletNotFoundError(f"Wallet not found for tenant {tenant_id}")
    return wallet


async def _apply_ledger_entry(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    entry_type: LedgerEntryType,
    amount: int,
    idempotency_key: str,
    reference_type: str | None = None,
    reference_id: str | None = None,
    metadata_json: dict[str, Any] | None = None,
) -> TransactionResult:
    if entry_type in (LedgerEntryType.CREDIT, LedgerEntryType.REFUND):
        await ensure_wallet_exists(session, tenant_id)

    wallet_result = await session.execute(
        select(CreditWallet)
        .where(CreditWallet.tenant_id == tenant_id)
        .with_for_update()
    )
    wallet = wallet_result.scalar_one_or_none()
    if wallet is None:
        raise WalletNotFoundError(f"Wallet not found for tenant {tenant_id}")

    existing_result = await session.execute(
        select(CreditLedgerEntry).where(
            CreditLedgerEntry.tenant_id == tenant_id,
            CreditLedgerEntry.idempotency_key == idempotency_key,
        )
    )
    existing_entry = existing_result.scalar_one_or_none()
    if existing_entry is not None:
        if (
            existing_entry.entry_type != entry_type.value
            or existing_entry.amount != amount
        ):
            raise IdempotencyKeyConflictError(
                "Idempotency-Key was already used with different transaction parameters."
            )
        return TransactionResult(
            wallet=WalletResponse.model_validate(wallet),
            entry=LedgerEntryResponse.model_validate(existing_entry),
            idempotent_replay=True,
        )

    if entry_type == LedgerEntryType.DEBIT:
        if wallet.balance < amount:
            raise InsufficientCreditsError(
                current_balance=wallet.balance,
                requested_amount=amount,
            )
        new_balance = wallet.balance - amount
    else:
        new_balance = wallet.balance + amount

    wallet.balance = new_balance
    wallet.version += 1

    entry = CreditLedgerEntry(
        tenant_id=tenant_id,
        wallet_id=wallet.id,
        entry_type=entry_type.value,
        amount=amount,
        balance_after=new_balance,
        idempotency_key=idempotency_key,
        reference_type=reference_type,
        reference_id=reference_id,
        metadata_json=metadata_json,
    )
    session.add(entry)
    await session.flush()
    await session.refresh(wallet)
    await session.refresh(entry)

    return TransactionResult(
        wallet=WalletResponse.model_validate(wallet),
        entry=LedgerEntryResponse.model_validate(entry),
        idempotent_replay=False,
    )


async def credit_wallet(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    amount: int,
    idempotency_key: str,
    reference_type: str | None = None,
    reference_id: str | None = None,
    metadata_json: dict[str, Any] | None = None,
) -> TransactionResult:
    return await _apply_ledger_entry(
        session,
        tenant_id=tenant_id,
        entry_type=LedgerEntryType.CREDIT,
        amount=amount,
        idempotency_key=idempotency_key,
        reference_type=reference_type,
        reference_id=reference_id,
        metadata_json=metadata_json,
    )


async def debit_wallet(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    amount: int,
    idempotency_key: str,
    reference_type: str | None = None,
    reference_id: str | None = None,
    metadata_json: dict[str, Any] | None = None,
) -> TransactionResult:
    return await _apply_ledger_entry(
        session,
        tenant_id=tenant_id,
        entry_type=LedgerEntryType.DEBIT,
        amount=amount,
        idempotency_key=idempotency_key,
        reference_type=reference_type,
        reference_id=reference_id,
        metadata_json=metadata_json,
    )


async def refund_wallet(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    amount: int,
    idempotency_key: str,
    reference_type: str | None = None,
    reference_id: str | None = None,
    metadata_json: dict[str, Any] | None = None,
) -> TransactionResult:
    return await _apply_ledger_entry(
        session,
        tenant_id=tenant_id,
        entry_type=LedgerEntryType.REFUND,
        amount=amount,
        idempotency_key=idempotency_key,
        reference_type=reference_type,
        reference_id=reference_id,
        metadata_json=metadata_json,
    )


async def list_ledger_entries(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    limit: int = 50,
    offset: int = 0,
) -> list[CreditLedgerEntry]:
    result = await session.execute(
        select(CreditLedgerEntry)
        .where(CreditLedgerEntry.tenant_id == tenant_id)
        .order_by(desc(CreditLedgerEntry.created_at))
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())
