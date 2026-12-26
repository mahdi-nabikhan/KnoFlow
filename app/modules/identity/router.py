from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.identity import service
from app.modules.identity.dependencies import AuthContext, get_auth_context
from app.modules.identity.exceptions import (
    EmailAlreadyExistsError,
    InactiveAccountError,
    InvalidCredentialsError,
    InvalidTokenError,
    TenantSlugAlreadyExistsError,
)
from app.modules.identity.schemas import (
    AuthResponse,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
    UserResponse,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Identity & Auth"])


@router.post(
    "/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED
)
async def register_endpoint(
    payload: RegisterRequest, session: Annotated[AsyncSession, Depends(get_db)]
) -> AuthResponse:
    try:
        return await service.register_tenant_and_owner(session=session, data=payload)

    except (EmailAlreadyExistsError, TenantSlugAlreadyExistsError) as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc


@router.post("/login", response_model=TokenPair, status_code=status.HTTP_200_OK)
async def login_endpoint(
    payload: LoginRequest, session: Annotated[AsyncSession, Depends(get_db)]
) -> TokenPair:
    try:
        return await service.login_user(session=session, data=payload)
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            details=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    except InactiveAccountError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc


@router.post("/refresh", response_model=TokenPair, status_code=status.HTTP_200_OK)
async def refresh_endpoint(
    payload: RefreshRequest, session: Annotated[AsyncSession, Depends(get_db)]
) -> TokenPair:
    try:
        return await service.referesh_token(
            session=session, referesh_token=payload.refresh_token
        )

    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)
        ) from exc
    except InactiveAccountError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc


@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
)
async def me_endpoint(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> UserResponse:
    try:
        user = await service.get_user_by_id(
            session,
            tenant_id=auth.tenant_id,
            user_id=auth.user_id,
        )
        return UserResponse.model_validate(user)
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except InactiveAccountError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
