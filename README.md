# KnoFlow

**KnoFlow** is a high-performance, multi-tenant Knowledge Management & RAG backend built with **FastAPI** and **PostgreSQL**. It is architected as a **Modular Monolith** with strict database-level tenant isolation (Row-Level Security), concurrency-safe credit accounting, and a pluggable storage and AI ingestion pipeline.

---

## Architecture Highlights

- **Modular Monolith:** Clean domain boundaries (`identity`, `credit_ledger`, `knowledge`) with independent models, schemas, services, exceptions, and routers—designed to scale without premature microservice overhead.
- **Database-Level Multi-Tenancy (PostgreSQL RLS):** Every tenant-scoped request injects `TenantDbSession`, which sets `app.current_tenant_id` inside the active transaction. PostgreSQL enforces `FORCE ROW LEVEL SECURITY` directly at the database layer.
- **Stateless JWT Auth (BFF-Ready):** Signed Access/Refresh tokens (`PyJWT`) carrying `sub`, `tid`, and `role` claims, ready to sit behind a BFF layer such as Next.js.
- **Concurrency & Idempotency:** Credit ledger operations prevent negative balances under concurrent debits and support `Idempotency-Key` headers to safely handle retry storms and detect payload conflicts (`409`).
- **Pluggable Storage Interface:** File persistence uses a `StorageBackend` protocol (`LocalStorageBackend` with path-traversal protection by default), allowing a drop-in swap to MinIO/S3 without changing service logic.

---

## Tech Stack

- **Framework:** FastAPI (Async), Python 3.12+
- **Database & Migrations:** PostgreSQL (with RLS), SQLAlchemy 2.0 (Async), Alembic
- **Authentication & Security:** PyJWT, `pwdlib`
- **Logging:** Structured JSON logging (`structlog` + `orjson`)
- **Testing & Tooling:** `pytest`, `pytest-asyncio`, `httpx`, `uv`, `ruff`

---

## Project Structure

```text
KnoFlow/
├── alembic/                  # Database migrations & RLS policies
├── app/
│   ├── core/                 # Config, async DB engine/session, logging middleware
│   ├── modules/
│   │   ├── identity/         # Tenants, users, JWT auth, RLS dependencies
│   │   ├── credit_ledger/    # Wallet, credit/debit/refund, idempotency
│   │   └── knowledge/        # Knowledge bases, documents, storage backend
│   └── main.py               # FastAPI app entrypoint
└── tests/                    # Async integration, concurrency & RLS tests
```

---

## Implementation Status & Roadmap

### Completed
- [x] **Core Infrastructure:** Environment configuration, async SQLAlchemy session management, and structured JSON request logging middleware.
- [x] **Identity & Multi-Tenancy (`identity`):**
  - Atomic Tenant + Owner registration, login, `/me` endpoint, and Access/Refresh token lifecycle.
  - Secure `CurrentAuth`, `CurrentTenantId`, and `TenantDbSession` dependencies with per-transaction RLS context.
- [x] **Credit Ledger (`credit_ledger`):**
  - Multi-tenant wallet supporting `credit`, `debit`, and `refund`.
  - Race-condition protection against negative balances under concurrent load.
  - `Idempotency-Key` support for retry deduplication and `409 Conflict` detection.
- [x] **Automated Test Suite:**
  - 11 passing async integration tests covering full Auth flows, 20-request concurrent debits, retry storms, idempotency conflicts, and cross-tenant RLS isolation.
- [x] **Knowledge Module Foundation (`knowledge`):**
  - `KnowledgeBase` and `Document` SQLAlchemy models with `SHA-256` deduplication constraints.
  - Alembic migration with `FORCE ROW LEVEL SECURITY` policies.
  - Domain exceptions and async `StorageBackend` protocol with `LocalStorageBackend`.

### In Progress & Planned
- [ ] **Knowledge Module APIs:**
  - Schemas, service layer, and endpoints for Knowledge Base CRUD and document upload/validation/listing/deletion (`.pdf`, `.docx`, `.txt`, `.md`).
  - Role-based access guard (`require_roles`) for privileged actions.
- [ ] **Object Storage Backend:** MinIO / S3-compatible implementation of `StorageBackend`.
- [ ] **Document Ingestion & Vector Search:**
  - Background worker pipeline (`PENDING` → `PROCESSING` → `READY` / `FAILED`).
  - Text extraction, chunking, embedding generation, and `pgvector` indexing.
- [ ] **RAG Query Engine & Billing Integration:**
  - Tenant-isolated semantic search and LLM-powered Q&A.
  - Real-time credit deduction via `credit_ledger` with `Idempotency-Key` on ingestion and queries.
- [ ] **Workspace RBAC & Team Management:** Granular `OWNER` / `ADMIN` / `MEMBER` permissions and workspace member invitations.

---

## Getting Started

### 1. Install Dependencies
```bash
uv sync
```

### 2. Configure Environment
Create a `.env` file in the project root with your PostgreSQL connection string and JWT settings (`DATABASE_URL`, `JWT_SECRET_KEY`, `JWT_ALGORITHM`, etc.).

### 3. Run Database Migrations
```bash
uv run alembic upgrade head
```

### 4. Start the Development Server
```bash
uv run uvicorn app.main:app --reload
```

### 5. Run Tests & Linting
```bash
uv run pytest -v
uv run ruff check .
```