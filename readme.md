AgentFlow — a Production-Grade Multi-Agent AI Backend Platform.

guideline for me

uv init
package are installed in at pyproject.toml


dev dependency
uv add --dev pytest pytest-asyncio ruff mypy

<!-- folder -->
app = have some sub folder
logs
tests

API version:
we will be having our api versioning of v1 for inital, if update we do it will be increase by v2 and so on

using my env.local instead of .env
docker compose --env-file .env.local up -d

pgAdmin is available at http://localhost:5050. Sign in with
`PGADMIN_DEFAULT_EMAIL` and `PGADMIN_DEFAULT_PASSWORD` from `.env.local`
(defaults: `admin@example.com` / `admin`). To connect to the Compose database,
use host `postgres`, port `5432`, database `app`, user `app`, and
`POSTGRES_PASSWORD`. The UI binds to localhost; set a strong
`PGADMIN_DEFAULT_PASSWORD` in `.env.local` before changing that binding.


to run the application
uv run uvicorn app.main:app --reload

alembic
uv run alembic init -t async migrations
