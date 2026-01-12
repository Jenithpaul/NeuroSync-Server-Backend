from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
    APP_NAME: str = "NeuroSync Server"
    DEBUG: bool = False
    
    # DATABASE
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "neurosync_db"
    POSTGRES_HOST: str = "postgres"
    POSTGRES_PORT: int = 5432

    # REDIS
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379

    # DOCKER
    # Socket path usually /var/run/docker.sock
    DOCKER_SOCKET_PATH: str = "unix:///var/run/docker.sock"

    # PATHS
    DATASET_PATH: str = "/app/datasets"

    class Config:
        env_file = ".env"
        extra = "ignore"

@lru_cache()
def get_settings():
    return Settings()
