from fastapi import FastAPI
from .core.config import settings
from .core.lifespan import lifespan

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Backend of Agent Flow",
    lifespan=lifespan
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
        "status": "healthty",
        "service": "agentflow"
    }

