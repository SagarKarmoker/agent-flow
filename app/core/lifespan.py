from fastapi import FastAPI
from .config import settings
from contextlib import asynccontextmanager


@asynccontextmanager
async def lifespan(app: FastAPI):
    print(f"starting {settings.APP_NAME}")

    # TODO: more code to implement
    yield

    # TODO: more code to implement

    print("Shutting down AgentFlow")
