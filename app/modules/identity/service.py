from uuid import UUID, uuid4

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.exceptions import (
    EmailAlreadyExistsError,
    InactiveAccountError,
    InvalidCredentialsError,
    InvalidTokenError,
    TenantSlugAlreadyExistsError,
)
from app.modules.identity.models import Tenant, User, UserRole
from app.modules.identity.schemas import (
    AuthResponse,
    LoginRequest,
    RegisterRequest,
    TenantResponse,
    TokenPair,
    UserResponse,
)
from app.modules.identity.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


async def _set_tenant_rls_context(session: AsyncSession, tenant_id: UUID) -> None:

    await session.execute(
        text("SELECT set_config('app.current_tenant_id',:tid,true)"),
        {"tid": str(tenant_id)},
    )


async def register_tenant_and_owner(
    session: AsyncSession, data: RegisterRequest
) -> AuthResponse:
    tenant_id = uuid4()
    normalized_email = data.email.strip().lower()
    normalized_slug = data.tenant_slug.strip().lower()

    await _set_tenant_rls_context(session=session, tenant_id=tenant_id)

    tenant = Tenant(
        id=tenant_id,
        name=data.tenant_name.strip(),
        slug=normalized_slug,
    )
    user = User(
        tenant_id=tenant_id,
        email=normalized_email,
        hashed_password=hash_password(data.password),
        fullname=data.fullname.strip() if data.fullname else None,
        role=UserRole.OWNER.value,
    )

    session.add_all([tenant, user])
    try:
        await session.flush()
    except IntegrityError as exc:
        orig_msg = str(exc.orig).lower()
        if "email" in orig_msg:
            raise EmailAlreadyExistsError(
                "An account with this email already exists."
            ) from exc
        if "slug" in orig_msg:
            raise TenantSlugAlreadyExistsError(
                "A workspace with this slug already exists."
            ) from exc
        raise

    await session.refresh(tenant)
    await session.refresh(user)

    tokens = TokenPair(
        access_token=create_access_token(
            user_id=user.id, tenant_id=tenant.id, role=user.role
        ),
        refresh_token=create_refresh_token(user_id=user.id, tenant_id=tenant.id),
    )

    return AuthResponse(
        user=UserResponse.model_validate(user),
        tenant=TenantResponse.model_validate(tenant),
        tokens=tokens,
    )


async def login_user(session: AsyncSession, data: LoginRequest) -> TokenPair:
    normalized_email = data.email.strip().lower()
    result = await session.execute(
        text("SELECT * FROM auth_lookup_user_by_email(:email)"),
        {"email": normalized_email},
    )
    row = result.mappings().first()

    if row is None or not verify_password(data.password, row["hashed_password"]):
        raise InvalidCredentialsError("invalid email or password")

    if not row["is_active"] or not row["tenant_is_active"]:
        raise InactiveAccountError("User account or workspace is inactive")

    return TokenPair(
        access_token=create_access_token(
            user_id=row["id"],
            tenant_id=row["tenant_id"],
            role=row["role"],
        ),
        refresh_token=create_refresh_token(
            user_id=row["id"], tenant_id=row["tenant_id"]
        ),
    )


async def referesh_token(session: AsyncSession, referesh_token: str) -> TokenPair:
    payload = decode_token(referesh_token, expacted_type="referesh")
    try:
        user_id = UUID(payload["sub"])
        tenant_id = UUID(payload["tid"])
    except (ValueError, TypeError) as exc:
        raise InvalidTokenError("malformed token identifiers") from exc

    await _set_tenant_rls_context(session, tenant_id=tenant_id)
    result = await session.execute(
        select(User, Tenant)
        .join(Tenant, Tenant.id == User.tenant_id)
        .where(User.id == user_id)
    )
    row = result.first()
    if row is None:
        raise InvalidTokenError("user no longer exist")
    user, tenant = row
    if not user.is_active or not tenant.is_active:
        raise InactiveAccountError("user account or workspace is inactive")

    return TokenPair(
        access_token=create_access_token(
            user_id=user.id, tenant_id=tenant.id, role=user.role
        ),
        refresh_token=create_refresh_token(user_id=user.id, tenant_id=tenant.id),
    )


async def get_user_by_id(
    session: AsyncSession, *, tenant_id: UUID, user_id: UUID
) -> User:
    await _set_tenant_rls_context(session=session, tenant_id=tenant_id)
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise InvalidTokenError("User not found.")
    if not user.is_active:
        raise InactiveAccountError("User account is inactive")
    return user
