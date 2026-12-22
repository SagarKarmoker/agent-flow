from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    APP_NAME: str = "Agent flow"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True
    
    DATABASE_URL: str = ("") #TODO: put here 
    REDIS_URL:str = "" #TODO: put here
    
    model_config = SettingsConfigDict(
        env_file=".env.local", #for local
        env_file_encoding="utf-8", # normal text
        extra="ignore",
    )
    
    

@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
