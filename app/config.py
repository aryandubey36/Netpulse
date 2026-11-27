import os
from dataclasses import dataclass

from dotenv import load_dotenv
from sqlalchemy import URL


load_dotenv()


@dataclass(frozen=True)
class Settings:
    mysql_host: str
    mysql_port: int
    mysql_db: str
    mysql_user: str
    mysql_password: str
    database_url: str
    repository_backend: str


def _load_settings() -> Settings:
    mysql_host = os.getenv("MYSQL_HOST", "localhost")
    mysql_port = int(os.getenv("MYSQL_PORT", "3306"))
    mysql_db = os.getenv("MYSQL_DB", "netpulse_db")
    mysql_user = os.getenv("MYSQL_USER", "netpulse_user")
    mysql_password = os.getenv("MYSQL_PASSWORD", "change_me")
    database_url = os.getenv("DATABASE_URL") or URL.create(
        "mysql+pymysql",
        username=mysql_user,
        password=mysql_password,
        host=mysql_host,
        port=mysql_port,
        database=mysql_db,
    ).render_as_string(hide_password=False)
    repository_backend = os.getenv("NETPULSE_REPOSITORY", "memory").lower()
    if repository_backend not in {"memory", "mysql"}:
        raise ValueError("NETPULSE_REPOSITORY must be 'memory' or 'mysql'")
    return Settings(
        mysql_host=mysql_host,
        mysql_port=mysql_port,
        mysql_db=mysql_db,
        mysql_user=mysql_user,
        mysql_password=mysql_password,
        database_url=database_url,
        repository_backend=repository_backend,
    )


settings = _load_settings()