"""Шар доступу до даних (Repository): усі звернення до БД зібрані тут.

Сервісний шар працює з репозиторієм і не пише SQL напряму.
"""
from datetime import date

from sqlalchemy import (MetaData, Table, create_engine, func, inspect, select,
                        text, update)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, joinedload

from .config import DB_NAME, SERVER_URLS, database_url
from .models import AIR_QUALITY_FIELDS, AirQuality, Weather


def get_engine(db: str) -> Engine:
    return create_engine(database_url(db), future=True)


def create_database(db: str) -> bool:
    """Створює базу weather на сервері, якщо її ще немає. Повертає True, якщо створено."""
    server = create_engine(SERVER_URLS[db], future=True, isolation_level="AUTOCOMMIT")
    with server.connect() as c:
        if db == "pg":
            exists = c.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": DB_NAME}).first()
            if not exists:
                c.execute(text(f'CREATE DATABASE "{DB_NAME}" ENCODING \'UTF8\''))
        else:
            exists = c.execute(text("SHOW DATABASES LIKE :n"), {"n": DB_NAME}).first()
            if not exists:
                c.execute(text(f"CREATE DATABASE `{DB_NAME}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_as_cs"))
    server.dispose()
    return not exists


class WeatherRepository:
    def __init__(self, engine: Engine):
        self.engine = engine

    # ---------------------------------------------------------------- схема
    def tables(self) -> dict[str, list[str]]:
        insp = inspect(self.engine)
        return {t: [c["name"] for c in insp.get_columns(t)]
                for t in insp.get_table_names() if t != "alembic_version"}

    def stage(self) -> str:
        """На якому етапі схема: 'empty', 'one_table', 'split', 'split+go_outside'."""
        t = self.tables()
        if "weather" not in t:
            return "empty"
        if "air_quality" not in t:
            return "one_table"
        return "split+go_outside" if "should_go_outside" in t["air_quality"] else "split"

    # ---------------------------------------------------------------- запис
    def insert_raw_rows(self, rows: list[dict]) -> int:
        """Етап 1: усе в одній таблиці weather (стан повітря — колонки air_quality_*).
        Таблицю беремо з БД (reflection), бо ORM-модель описує вже кінцеву схему."""
        weather = Table("weather", MetaData(), autoload_with=self.engine)
        with self.engine.begin() as c:
            c.execute(weather.insert(), rows)
        return len(rows)

    def fill_go_outside(self, rule) -> int:
        """Заповнює колонку should_go_outside одним UPDATE за правилом із сервісного шару."""
        with Session(self.engine) as s:
            res = s.execute(update(AirQuality).values(should_go_outside=rule))
            s.commit()
            return res.rowcount

    # ---------------------------------------------------------------- читання
    def find(self, country: str, day: date, location: str | None = None) -> list[Weather]:
        with Session(self.engine) as s:
            q = (select(Weather).options(joinedload(Weather.air_quality))
                 .where(func.lower(Weather.country) == country.lower(), Weather.last_updated == day))
            if location:
                q = q.where(func.lower(Weather.location_name) == location.lower())
            return list(s.scalars(q.order_by(Weather.location_name)).unique())

    def dates_for(self, country: str, limit: int = 5) -> list[date]:
        with self.engine.connect() as c:
            rows = c.execute(text("SELECT DISTINCT last_updated FROM weather WHERE lower(country) = :c "
                                  "ORDER BY last_updated DESC LIMIT :n"), {"c": country.lower(), "n": limit})
            return [r[0] for r in rows]

    def stats(self) -> dict:
        """Зведення для порівняння двох БД і перевірки, що міграції не загубили дані."""
        st = self.stage()
        out = {"stage": st}
        if st == "empty":
            return out
        with self.engine.connect() as c:
            out["weather_rows"] = c.execute(text("SELECT count(*) FROM weather")).scalar()
            out["countries"] = c.execute(text("SELECT count(DISTINCT country) FROM weather")).scalar()
            out["sum_wind_kph"] = round(float(c.execute(text("SELECT coalesce(sum(wind_kph),0) FROM weather")).scalar()), 1)
            if st == "one_table":
                out["sum_pm2_5"] = round(float(c.execute(text("SELECT coalesce(sum(air_quality_pm2_5),0) FROM weather")).scalar()), 1)
            else:
                out["air_quality_rows"] = c.execute(text("SELECT count(*) FROM air_quality")).scalar()
                out["sum_pm2_5"] = round(float(c.execute(text("SELECT coalesce(sum(pm2_5),0) FROM air_quality")).scalar()), 1)
                if st == "split+go_outside":
                    for v, k in ((True, "go_outside_yes"), (False, "go_outside_no")):
                        out[k] = c.execute(text("SELECT count(*) FROM air_quality WHERE should_go_outside = :v"), {"v": v}).scalar()
                    out["go_outside_null"] = c.execute(text("SELECT count(*) FROM air_quality WHERE should_go_outside IS NULL")).scalar()
        return out


__all__ = ["WeatherRepository", "get_engine", "create_database", "AIR_QUALITY_FIELDS"]
