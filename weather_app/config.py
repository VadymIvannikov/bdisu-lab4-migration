"""Шар конфігурації: звідки брати підключення до БД.

Дві бази з однаковою схемою:
  pg    — PostgreSQL  (портативний, D:\\bdisu-labs\\lab3-postgres, порт 5433)
  mysql — MySQL       (портативний, D:\\bdisu-labs\\lab4-migration\\mysql, порт 3307)

Адресу можна перевизначити змінними середовища PG_URL / MYSQL_URL.
"""
import os

DB_NAME = "weather"

SERVER_URLS = {
    "pg": os.environ.get("PG_SERVER_URL", "postgresql+psycopg2://postgres@127.0.0.1:5433/postgres"),
    "mysql": os.environ.get("MYSQL_SERVER_URL", "mysql+pymysql://root@127.0.0.1:3307/"),
}

DATABASE_URLS = {
    "pg": os.environ.get("PG_URL", f"postgresql+psycopg2://postgres@127.0.0.1:5433/{DB_NAME}"),
    "mysql": os.environ.get("MYSQL_URL", f"mysql+pymysql://root@127.0.0.1:3307/{DB_NAME}?charset=utf8mb4"),
}


def database_url(db: str) -> str:
    if db not in DATABASE_URLS:
        raise ValueError(f"невідома БД {db!r}, очікується одна з {list(DATABASE_URLS)}")
    return DATABASE_URLS[db]
