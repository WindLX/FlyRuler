from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    API_V1_STR: str = "/api"
    PROJECT_NAME: str = "FlyRuler Server"

    # 允许跨域的源，生产环境需修改
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://192.168.192.201:5173",
    ]

    class Config:
        env_file = ".env"


settings = Settings()
