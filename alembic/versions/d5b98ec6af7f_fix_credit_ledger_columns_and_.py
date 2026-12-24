"""fix credit ledger columns and constraints

Revision ID: d5b98ec6af7f
Revises: 3790a3b79205
Create Date: 2026-12-24 12:20:04.854328

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d5b98ec6af7f"
down_revision: str | Sequence[str] | None = "3790a3b79205"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # 1. اضافه کردن updated_at به credit_wallets
    op.add_column(
        "credit_wallets",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

    # 2. اصلاح ستون idempotncy_key به idempotency_key (طول 128 و NOT NULL)
    op.alter_column(
        "credit_ledger_entries",
        "idempotncy_key",
        new_column_name="idempotency_key",
        existing_type=sa.String(length=64),
        type_=sa.String(length=128),
        existing_nullable=True,
        nullable=False,
    )

    # 3. اصلاح ستون reference_type به nullable=True و طول 64
    op.alter_column(
        "credit_ledger_entries",
        "reference_type",
        existing_type=sa.String(length=128),
        type_=sa.String(length=64),
        existing_nullable=False,
        nullable=True,
    )

    # 4. حذف قیدهای قدیمی و ساخت قیدهای اصلاح‌شده + UniqueConstraint برای Idempotency
    op.execute(
        "ALTER TABLE credit_ledger_entries "
        "DROP CONSTRAINT IF EXISTS ck_credit_ledger_entries_positive_amount;"
    )
    op.execute(
        "ALTER TABLE credit_ledger_entries "
        "DROP CONSTRAINT IF EXISTS ck_credit_ledger_entries_uq_credit_ledger_entries_tenant_idempotentcy;"
    )

    op.create_check_constraint(
        "ck_credit_ledger_entries_positive_amount",
        "credit_ledger_entries",
        "amount > 0",
    )
    op.create_check_constraint(
        "ck_credit_ledger_entries_valid_entry_type",
        "credit_ledger_entries",
        "entry_type IN ('CREDIT', 'DEBIT', 'REFUND')",
    )
    op.create_unique_constraint(
        "uq_credit_ledger_entries_tenant_idempotency",
        "credit_ledger_entries",
        ["tenant_id", "idempotency_key"],
    )


def downgrade() -> None:
    """Downgrade schema."""
    raise RuntimeError(
        "Forward-only migrations: downgrade is disabled. "
        "Create a new corrective migration instead."
    )
