"""Шар представлення: консольний інтерфейс.

Приклади:
  python -m weather_app.cli --db pg create-db
  python -m weather_app.cli --db pg migrate 0001
  python -m weather_app.cli --db pg import data/GlobalWeatherRepository.csv
  python -m weather_app.cli --db pg migrate head
  python -m weather_app.cli --db pg fill-go-outside
  python -m weather_app.cli --db pg show --country Ukraine --date 2024-05-16
  python -m weather_app.cli --db pg show            (інтерактивно: спитає країну і дату)
  python -m weather_app.cli compare                 (порівняння PostgreSQL і MySQL)
  python -m weather_app.cli --db mysql pipeline data/GlobalWeatherRepository.csv
"""
import argparse
import os
import sys
import time
from datetime import date

from alembic import command
from alembic.config import Config

from .repository import WeatherRepository, create_database, get_engine
from .services import AirQualityService, ImportService, WeatherService

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_TITLES = {"pg": "PostgreSQL", "mysql": "MySQL"}


def alembic_cfg(db: str) -> Config:
    cfg = Config(os.path.join(ROOT, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(ROOT, "migrations"))
    cfg.attributes["db"] = db
    return cfg


def print_stats(repo: WeatherRepository, title: str):
    print(f"--- {title}")
    for k, v in repo.stats().items():
        print(f"    {k:16} {v}")


def cmd_pipeline(db: str, csv_path: str, limit: int | None):
    """Повний шлях: з нуля -> етап 1 + дані -> етап 2 -> етап 3. Перевіряє, що дані не губляться."""
    print(f"######## {DB_TITLES[db]}: повний прогін міграцій ########")
    print("створено базу weather" if create_database(db) else "база weather вже існує")
    cfg = alembic_cfg(db)
    repo = WeatherRepository(get_engine(db))

    print("\n[0] downgrade base — починаємо з порожньої схеми"); command.downgrade(cfg, "base")
    print_stats(repo, "після downgrade base")

    print("\n[1] upgrade 0001 — таблиця weather, усе в одній купі"); command.upgrade(cfg, "0001")
    t0 = time.perf_counter()
    res = ImportService(repo).import_csv(csv_path, limit)
    print(f"    імпорт CSV: {res['imported']} рядків за {time.perf_counter() - t0:.1f} с "
          f"(пропущено {res['skipped']}; у CSV {res['csv_columns_total']} колонок, в ORM описано лише потрібні)")
    before = repo.stats(); print_stats(repo, "етап 1")

    print("\n[2] upgrade 0002 — стан повітря переноситься в окрему таблицю air_quality"); command.upgrade(cfg, "0002")
    after = repo.stats(); print_stats(repo, "етап 2")
    ok = (before["weather_rows"] == after["weather_rows"] == after["air_quality_rows"]
          and before["sum_pm2_5"] == after["sum_pm2_5"])
    print(f"    перевірка збереження даних: {'OK, нічого не втрачено' if ok else 'ПОМИЛКА'}")

    print("\n[3] upgrade 0003 — колонка should_go_outside"); command.upgrade(cfg, "0003")
    n = AirQualityService(repo).fill_go_outside()
    print(f"    сервісний шар заповнив should_go_outside у {n} рядках")
    print_stats(repo, "етап 3 (кінцевий)")

    print("\n[4] перевірка відкату: downgrade 0001 і знову upgrade head")
    command.downgrade(cfg, "0001")
    back = repo.stats(); print_stats(repo, "після downgrade до 0001")
    print(f"    дані після відкату: {'OK' if back['sum_pm2_5'] == before['sum_pm2_5'] and back['weather_rows'] == before['weather_rows'] else 'ПОМИЛКА'}")
    command.upgrade(cfg, "head")
    AirQualityService(repo).fill_go_outside()
    print_stats(repo, "знову head")


def cmd_show(db: str, country: str | None, day: str | None, location: str | None):
    svc = WeatherService(WeatherRepository(get_engine(db)))
    if country and day:
        print(svc.report(country, date.fromisoformat(day), location))
        return
    print("Пошук погоди. Порожній рядок — вихід.")
    while True:
        country = input("Країна: ").strip()
        if not country:
            break
        day = input("Дата (РРРР-ММ-ДД): ").strip()
        try:
            print(svc.report(country, date.fromisoformat(day)))
        except ValueError:
            print("Неправильна дата, приклад: 2024-05-16")


def cmd_compare():
    rows = {db: WeatherRepository(get_engine(db)).stats() for db in ("pg", "mysql")}
    keys = sorted(set(rows["pg"]) | set(rows["mysql"]), key=lambda k: list(rows["pg"]).index(k) if k in rows["pg"] else 99)
    print(f"{'':18}{'PostgreSQL':>14}{'MySQL':>14}")
    for k in keys:
        a, b = rows["pg"].get(k), rows["mysql"].get(k)
        print(f"{k:18}{str(a):>14}{str(b):>14}  {'=' if a == b else '≠'}")
    same = rows["pg"] == rows["mysql"]
    print("\nБази однакові." if same else "\nБази відрізняються!")
    return same


def main(argv=None):
    p = argparse.ArgumentParser(prog="weather_app", description="Погодна БД: міграції PostgreSQL / MySQL")
    p.add_argument("--db", choices=["pg", "mysql"], default="pg")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("create-db")
    m = sub.add_parser("migrate"); m.add_argument("revision", help="0001 / 0002 / 0003 / head")
    d = sub.add_parser("downgrade"); d.add_argument("revision", help="base / 0001 / 0002")
    i = sub.add_parser("import"); i.add_argument("csv"); i.add_argument("--limit", type=int)
    sub.add_parser("fill-go-outside")
    s = sub.add_parser("show"); s.add_argument("--country"); s.add_argument("--date"); s.add_argument("--location")
    sub.add_parser("stats")
    sub.add_parser("compare")
    pl = sub.add_parser("pipeline"); pl.add_argument("csv"); pl.add_argument("--limit", type=int)
    a = p.parse_args(argv)

    if a.cmd == "create-db":
        print("створено" if create_database(a.db) else "вже існує")
    elif a.cmd == "migrate":
        command.upgrade(alembic_cfg(a.db), a.revision)
    elif a.cmd == "downgrade":
        command.downgrade(alembic_cfg(a.db), a.revision)
    elif a.cmd == "import":
        print(ImportService(WeatherRepository(get_engine(a.db))).import_csv(a.csv, a.limit))
    elif a.cmd == "fill-go-outside":
        print("оновлено рядків:", AirQualityService(WeatherRepository(get_engine(a.db))).fill_go_outside())
    elif a.cmd == "show":
        cmd_show(a.db, a.country, a.date, a.location)
    elif a.cmd == "stats":
        print_stats(WeatherRepository(get_engine(a.db)), DB_TITLES[a.db])
    elif a.cmd == "compare":
        sys.exit(0 if cmd_compare() else 1)
    elif a.cmd == "pipeline":
        cmd_pipeline(a.db, a.csv, a.limit)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
