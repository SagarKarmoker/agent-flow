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


to run the application
uv run uvicorn app.main:app --reload

alembic
uv run alembic init -t async migrations
