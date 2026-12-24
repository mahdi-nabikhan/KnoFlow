"""enable rls and app role for credit ledger

Revision ID: 3790a3b79205
Revises: 176f54b5ed53
Create Date: 2026-12-24 09:33:33.600803

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3790a3b79205"
down_revision: str | Sequence[str] | None = "176f54b5ed53"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'knoflow_app') THEN
                CREATE ROLE knoflow_app
                LOGIN
                PASSWORD 'knoflow_app_dev_password'
                NOSUPERUSER
                NOCREATEDB
                NOCREATEROLE
                NOBYPASSRLS;
            END IF;
        END
        $$;
    """)

    op.execute("GRANT USAGE ON SCHEMA public TO knoflow_app;")
    op.execute("GRANT SELECT, INSERT, UPDATE ON credit_wallets TO knoflow_app;")
    op.execute("GRANT SELECT, INSERT ON credit_ledger_entries TO knoflow_app;")

    op.execute("ALTER TABLE credit_wallets ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE credit_wallets FORCE ROW LEVEL SECURITY;")

    op.execute("ALTER TABLE credit_ledger_entries ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE credit_ledger_entries FORCE ROW LEVEL SECURITY;")

    op.execute("""
        CREATE POLICY tenant_isolation_credit_wallets
        ON credit_wallets
        AS PERMISSIVE
        FOR ALL
        TO knoflow_app
        USING (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
        )
        WITH CHECK (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
        );
    """)

    op.execute("""
        CREATE POLICY tenant_isolation_credit_ledger_entries
        ON credit_ledger_entries
        AS PERMISSIVE
        FOR ALL
        TO knoflow_app
        USING (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
        )
        WITH CHECK (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
        );
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Forward-only migrations: downgrade is disabled. "
        "Create a new corrective migration instead."
    )
