from fastapi import FastAPI
from .core.config import settings
from .core.lifespan import lifespan
from app.api.v1.auth import router as auth_router
from app.api.v1.conversations import router as conversation_router

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Backend of Agent Flow",
    lifespan=lifespan
)


# other routes
app.include_router(
    auth_router,
    prefix="/api/v1"
)
app.include_router(
    conversation_router,
    prefix="/api/v1"
)


@app.get('/')
def root():
    return {
        "application": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "message": "welcome to agentflow backend using fastapi"
    }
    
    
@app.get('/health')
def health():
    return {
        "status": "healthy",
        "service": "agentflow"
    }

