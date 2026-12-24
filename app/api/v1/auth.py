from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.security import InvalidTokenError, IssuedTokenPair
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthTokenResponse,
    LoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    UserPublic,
)
from app.services.auth_service import (
    AuthService,
    EmailAlreadyRegistered,
    InvalidCredentials,
    InvalidRefreshToken,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _token_response(user: User, tokens: IssuedTokenPair) -> AuthTokenResponse:
    return AuthTokenResponse(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        expires_in=tokens.access_expires_in,
        user=user,
    )


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    payload: RegisterRequest,
    session: AsyncSession = Depends(get_db),
) -> AuthTokenResponse:
    service = AuthService(session)
    try:
        result = await service.register(
            email=str(payload.email),
            full_name=payload.full_name,
            password=payload.password.get_secret_value(),
        )
    except EmailAlreadyRegistered:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        ) from None
    return _token_response(result.user, result.tokens)


@router.post("/login", response_model=AuthTokenResponse)
async def login(
    payload: LoginRequest,
    session: AsyncSession = Depends(get_db),
) -> AuthTokenResponse:
    service = AuthService(session)
    try:
        result = await service.login(
            email=str(payload.email),
            password=payload.password.get_secret_value(),
        )
    except InvalidCredentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    return _token_response(result.user, result.tokens)


@router.post("/refresh", response_model=AuthTokenResponse)
async def refresh(
    payload: RefreshTokenRequest,
    session: AsyncSession = Depends(get_db),
) -> AuthTokenResponse:
    try:
        result = await AuthService(session).refresh(
            payload.refresh_token.get_secret_value()
        )
    except (InvalidRefreshToken, InvalidTokenError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    return _token_response(result.user, result.tokens)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    payload: RefreshTokenRequest,
    session: AsyncSession = Depends(get_db),
) -> Response:
    try:
        await AuthService(session).logout(
            payload.refresh_token.get_secret_value()
        )
    except (InvalidRefreshToken, InvalidTokenError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=UserPublic)
async def current_user(
    user: User = Depends(get_current_user),
) -> User:
    return user
