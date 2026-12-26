from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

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
    if credentails is None or credentails.schema.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_token(credentails.credentials, expacted_type="access")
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
