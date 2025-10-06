from pydantic import BaseModel
import os


class Settings(BaseModel):
    SECRET_KEY: str = os.getenv("SECRET_KEY", "change-me")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")


    POSTGRES_USER: str = os.getenv("POSTGRES_USER", "expense_user")
    POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "expense_pass")
    POSTGRES_DB: str = os.getenv("POSTGRES_DB", "expense_db")
    POSTGRES_HOST: str = os.getenv("POSTGRES_HOST", "db")
    POSTGRES_PORT: str = os.getenv("POSTGRES_PORT", "5432")
    DATABASE_URL: str = os.getenv("DATABASE_URL",
        f"postgresql+psycopg2://{os.getenv('POSTGRES_USER','expense_user')}:{os.getenv('POSTGRES_PASSWORD','expense_pass')}@{os.getenv('POSTGRES_HOST','db')}:{os.getenv('POSTGRES_PORT','5432')}/{os.getenv('POSTGRES_DB','expense_db')}")

settings = Settings()