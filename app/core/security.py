import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Literal

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import HashVerificationError, UnknownHashError

from app.core.config import settings

TokenType = Literal["access", "refresh"]
JWT_ALGORITHM = "HS256"
password_hasher = PasswordHash.recommended()


class InvalidTokenError(ValueError):
    pass


@dataclass(frozen=True)
class TokenClaims:
    user_id: uuid.UUID
    token_id: uuid.UUID
    token_type: TokenType
    family_id: uuid.UUID | None


@dataclass(frozen=True)
class IssuedTokenPair:
    access_token: str
    refresh_token: str
    access_expires_in: int
    refresh_expires_at: datetime
    family_id: uuid.UUID


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password, password_hash)
    except (HashVerificationError, UnknownHashError):
        return False


@lru_cache(maxsize=1)
def _dummy_password_hash() -> str:
    return hash_password(secrets.token_urlsafe(32))


def dummy_password_hash() -> str:
    return _dummy_password_hash()


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_token_pair(
    user_id: uuid.UUID,
    family_id: uuid.UUID | None = None,
) -> IssuedTokenPair:
    now = datetime.now(timezone.utc)
    family_id = family_id or uuid.uuid4()
    access_expires_at = now + timedelta(
        minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    )
    refresh_expires_at = now + timedelta(
        days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS
    )

    access_token = _encode_token(
        user_id=user_id,
        token_type="access",
        issued_at=now,
        expires_at=access_expires_at,
    )
    refresh_token = _encode_token(
        user_id=user_id,
        token_type="refresh",
        issued_at=now,
        expires_at=refresh_expires_at,
        family_id=family_id,
    )

    return IssuedTokenPair(
        access_token=access_token,
        refresh_token=refresh_token,
        access_expires_in=int((access_expires_at - now).total_seconds()),
        refresh_expires_at=refresh_expires_at,
        family_id=family_id,
    )


def decode_token(token: str, expected_type: TokenType) -> TokenClaims:
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY.get_secret_value(),
            algorithms=[JWT_ALGORITHM],
            options={"require": ["exp", "iat", "sub", "jti", "type"]},
        )
    except jwt.InvalidTokenError as error:
        raise InvalidTokenError from error

    if payload.get("type") != expected_type:
        raise InvalidTokenError

    subject = payload.get("sub")
    token_id = payload.get("jti")
    family_value = payload.get("family_id")
    if not isinstance(subject, str) or not isinstance(token_id, str):
        raise InvalidTokenError

    try:
        user_id = uuid.UUID(subject)
        parsed_token_id = uuid.UUID(token_id)
        family_id = uuid.UUID(family_value) if family_value is not None else None
    except (ValueError, TypeError, AttributeError) as error:
        raise InvalidTokenError from error

    if expected_type == "refresh" and family_id is None:
        raise InvalidTokenError

    return TokenClaims(
        user_id=user_id,
        token_id=parsed_token_id,
        token_type=expected_type,
        family_id=family_id,
    )


def _encode_token(
    *,
    user_id: uuid.UUID,
    token_type: TokenType,
    issued_at: datetime,
    expires_at: datetime,
    family_id: uuid.UUID | None = None,
) -> str:
    payload: dict[str, str | datetime] = {
        "sub": str(user_id),
        "jti": str(uuid.uuid4()),
        "type": token_type,
        "iat": issued_at,
        "exp": expires_at,
    }
    if family_id is not None:
        payload["family_id"] = str(family_id)

    return jwt.encode(
        payload,
        settings.JWT_SECRET_KEY.get_secret_value(),
        algorithm=JWT_ALGORITHM,
    )
