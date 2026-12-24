import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.repositories.refresh_token_repo import RefreshTokenRepo
from app.repositories.user_repo import UserRepo
from app.core.security import (
    IssuedTokenPair,
    decode_token,
    dummy_password_hash,
    hash_password,
    hash_refresh_token,
    issue_token_pair,
    verify_password,
)


class EmailAlreadyRegistered(Exception):
    pass


class InvalidCredentials(Exception):
    pass


class InvalidRefreshToken(Exception):
    pass


@dataclass(frozen=True)
class AuthResult:
    user: User
    tokens: IssuedTokenPair


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.user_repo = UserRepo(session)
        self.refresh_token_repo = RefreshTokenRepo(session)

    async def register(
        self,
        *,
        email: str,
        full_name: str,
        password: str,
    ) -> AuthResult:
        password_hash = hash_password(password)

        try:
            async with self.session.begin():
                if await self.user_repo.get_by_email(email):
                    raise EmailAlreadyRegistered

                user = await self.user_repo.create(
                    email=email,
                    full_name=full_name,
                    password_hash=password_hash,
                )
                tokens = issue_token_pair(user.id)
                await self._store_refresh_token(user.id, tokens)
        except IntegrityError as error:
            if await self.user_repo.get_by_email(email) is not None:
                raise EmailAlreadyRegistered from error
            raise

        return AuthResult(user=user, tokens=tokens)

    async def login(self, *, email: str, password: str) -> AuthResult:
        async with self.session.begin():
            user = await self.user_repo.get_by_email(email)
            stored_hash = (
                user.password_hash
                if user is not None and user.password_hash is not None
                else dummy_password_hash()
            )
            password_matches = verify_password(password, stored_hash)

            if user is None or user.password_hash is None or not password_matches:
                raise InvalidCredentials

            tokens = issue_token_pair(user.id)
            await self._store_refresh_token(user.id, tokens)

        return AuthResult(user=user, tokens=tokens)

    async def refresh(self, refresh_token: str) -> AuthResult:
        claims = decode_token(refresh_token, expected_type="refresh")
        family_id = claims.family_id
        if family_id is None:
            raise InvalidRefreshToken

        now = datetime.now(timezone.utc)
        token_hash = hash_refresh_token(refresh_token)
        result: AuthResult | None = None
        invalid = False

        async with self.session.begin():
            stored_token = await self.refresh_token_repo.get_by_hash(
                token_hash,
                for_update=True,
            )
            if (
                stored_token is None
                or stored_token.user_id != claims.user_id
                or stored_token.family_id != family_id
            ):
                invalid = True
            elif stored_token.revoked_at is not None:
                await self.refresh_token_repo.revoke_family(family_id, now)
                invalid = True
            else:
                expires_at = stored_token.expires_at
                if expires_at.tzinfo is None:
                    expires_at = expires_at.replace(tzinfo=timezone.utc)

                if expires_at <= now:
                    stored_token.revoked_at = now
                    invalid = True
                else:
                    user = await self.user_repo.get_by_id(claims.user_id)
                    if user is None:
                        await self.refresh_token_repo.revoke_family(family_id, now)
                        invalid = True
                    else:
                        stored_token.revoked_at = now
                        tokens = issue_token_pair(
                            user.id,
                            family_id=family_id,
                        )
                        await self._store_refresh_token(user.id, tokens)
                        result = AuthResult(user=user, tokens=tokens)

        if invalid or result is None:
            raise InvalidRefreshToken
        return result

    async def logout(self, refresh_token: str) -> None:
        claims = decode_token(refresh_token, expected_type="refresh")
        family_id = claims.family_id
        if family_id is None:
            raise InvalidRefreshToken

        async with self.session.begin():
            stored_token = await self.refresh_token_repo.get_by_hash(
                hash_refresh_token(refresh_token),
                for_update=True,
            )
            if (
                stored_token is not None
                and stored_token.user_id == claims.user_id
                and stored_token.family_id == family_id
            ):
                await self.refresh_token_repo.revoke_family(
                    family_id,
                    datetime.now(timezone.utc),
                )

    async def _store_refresh_token(
        self,
        user_id: uuid.UUID,
        tokens: IssuedTokenPair,
    ) -> None:
        await self.refresh_token_repo.create(
            user_id=user_id,
            family_id=tokens.family_id,
            token_hash=hash_refresh_token(tokens.refresh_token),
            expires_at=tokens.refresh_expires_at,
        )
