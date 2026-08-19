from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """تنظیمات کلی برنامه - از فایل .env یا متغیرهای محیطی خوانده می‌شود"""

    APP_NAME: str = "Zarkam MRP Engine"
    ENV: str = "development"

    # دیتابیس - پیش‌فرض SQLite برای توسعه سریع، در پروداکشن PostgreSQL
    DATABASE_URL: str = "sqlite:///./mrp.db"

    # امنیت / JWT
    SECRET_KEY: str = "CHANGE_ME_IN_PRODUCTION_env_secret_key"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8  # 8 ساعت

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    class Config:
        env_file = ".env"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
