# Agent Flow API

## Authentication

The API uses HS256 JWT access tokens and rotating refresh tokens. Set
`JWT_SECRET_KEY` to a unique random value of at least 32 characters; generate
one with `openssl rand -hex 32`. The access token lifetime defaults to 15
minutes and the refresh token lifetime defaults to 7 days.

Apply database changes before starting the API:

```bash
cp .env.example .env.local
# Set DATABASE_URL and JWT_SECRET_KEY in .env.local.
uv run alembic upgrade head
```

Authentication endpoints are mounted under `/api/v1/auth`:

- `POST /register` creates an account and returns an access/refresh token pair.
- `POST /login` authenticates with email and password.
- `POST /refresh` rotates a refresh token. Reusing a revoked token revokes its
  token family.
- `POST /logout` revokes the refresh token family.
- `GET /me` returns the authenticated user.

Use the access token in the `Authorization: Bearer <access_token>` header for
protected routes. User passwords are stored as Argon2 hashes; raw refresh
tokens are not stored in the database. Logout and refresh-token replay revoke
the refresh-token family; already issued access tokens remain valid until their
short expiration time. Accounts that existed before this migration have no
password hash and need a separate password-provisioning or reset flow before
they can log in. Email verification and password recovery are not included.