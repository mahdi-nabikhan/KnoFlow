from collections.abc import AsyncGenerator, Callable
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionFactory, get_db
from app.modules.identity.exceptions import InvalidTokenError
from app.modules.identity.models import UserRole
from app.modules.identity.security import decode_token

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True, slots=True)
class AuthContext:
    user_id: UUID
    tenant_id: UUID
    role: UserRole


async def get_auth_context(
    credentails: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> AuthContext:
    if credentails is None or credentails.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_token(credentails.credentials, expected_type="access")
        return AuthContext(
            user_id=UUID(payload["sub"]),
            tenant_id=UUID(payload["tid"]),
            role=UserRole(payload["role"]),
        )
    except (InvalidTokenError, ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=" invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


async def get_current_tenant_id(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> UUID:
    return auth.tenant_id


async def get_tenant_db(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionFactory() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
            {"tenant_id": str(auth.tenant_id)},
        )
        yield session


def require_roles(*allowed_roles: UserRole) -> Callable:
    async def _role_guard(auth: CurrentAuth) -> AuthContext:
        if auth.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this action",
            )
        return auth

    return _role_guard


DbSession = Annotated[AsyncSession, Depends(get_db)]
CurrentAuth = Annotated[AuthContext, Depends(get_auth_context)]
CurrentTenantId = Annotated[UUID, Depends(get_current_tenant_id)]
TenantDbSession = Annotated[AsyncSession, Depends(get_tenant_db)]
