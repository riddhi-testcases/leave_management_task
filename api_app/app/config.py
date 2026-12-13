import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "development-secret-change-me")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "development-jwt-secret-change-me")
    project_dir = Path(__file__).resolve().parents[2]
    default_database = project_dir / "leave.db"
    database_uri = os.getenv("DATABASE_URI")
    if database_uri and database_uri.startswith("sqlite:///"):
        database_path = database_uri[len("sqlite:///"):]
        if database_path != ":memory:" and not Path(database_path).is_absolute():
            database_uri = "sqlite:///" + (project_dir / database_path).as_posix()
    SQLALCHEMY_DATABASE_URI = database_uri or "sqlite:///" + default_database.as_posix()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=int(os.getenv("JWT_EXPIRE_MINUTES", "60")))
    CACHE_TYPE = "SimpleCache"
    CACHE_DEFAULT_TIMEOUT = 60
