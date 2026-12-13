"""Сервісний шар (бізнес-логіка): імпорт CSV, правило «чи варто виходити на вулицю», звіт для користувача."""
import csv
from datetime import date, datetime, time

from sqlalchemy import and_, case

from .models import AIR_QUALITY_CSV_COLUMNS, WIND_DIRECTIONS, AirQuality
from .repository import WeatherRepository

REQUIRED_CSV_COLUMNS = ["country", "location_name", "last_updated", "sunrise", "temperature_celsius",
                        "condition_text", "humidity", "wind_kph", "wind_degree", "wind_direction",
                        *AIR_QUALITY_CSV_COLUMNS]

# ------------------------------------------------------------------ правило «чи варто виходити»
# Так, якщо повітря добре або помірне:
#   US EPA index 1–2 (Good / Moderate),
#   PM2.5 <= 35.4 мкг/м³ і PM10 <= 154 мкг/м³ (межі категорії Moderate за шкалою US EPA),
#   озон O3 <= 180 мкг/м³ (вище — інформаційний поріг ЄС).
# Немає даних або значення некоректні (від'ємні) -> NULL («невідомо»).
EPA_MAX, PM25_MAX, PM10_MAX, O3_MAX = 2, 35.4, 154, 180


def go_outside(epa, pm2_5, pm10, ozone) -> bool | None:
    """Те саме правило для одного запису (використовується в звіті й тестах)."""
    vals = (epa, pm2_5, pm10, ozone)
    if any(v is None or v < 0 for v in vals):
        return None
    return epa <= EPA_MAX and pm2_5 <= PM25_MAX and pm10 <= PM10_MAX and ozone <= O3_MAX


def go_outside_sql():
    """Правило у вигляді SQL-виразу: заповнення всієї таблиці одним UPDATE."""
    a = AirQuality
    unknown = (a.us_epa_index.is_(None) | a.pm2_5.is_(None) | a.pm10.is_(None) | a.ozone.is_(None)
               | (a.pm2_5 < 0) | (a.pm10 < 0) | (a.ozone < 0) | (a.us_epa_index < 0))
    good = and_(a.us_epa_index <= EPA_MAX, a.pm2_5 <= PM25_MAX, a.pm10 <= PM10_MAX, a.ozone <= O3_MAX)
    return case((unknown, None), (good, True), else_=False)


# ------------------------------------------------------------------ імпорт CSV
def _float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _int(v):
    f = _float(v)
    return int(f) if f is not None else None


def _date(v) -> date | None:
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(v.strip(), fmt).date()
        except (AttributeError, ValueError):
            pass
    return None


def _time(v) -> time | None:
    """'04:50 AM' -> 04:50; 'No sunrise' (полярні регіони) -> None."""
    try:
        return datetime.strptime(v.strip(), "%I:%M %p").time()
    except (AttributeError, ValueError):
        return None


def parse_row(r: dict) -> dict | None:
    day = _date(r.get("last_updated"))
    if not r.get("country") or day is None:
        return None
    wd = (r.get("wind_direction") or "").strip().upper()
    row = {
        "country": r["country"].strip()[:100],
        "location_name": (r.get("location_name") or "").strip()[:100] or None,
        "last_updated": day,
        "sunrise": _time(r.get("sunrise")),
        "temperature_celsius": _float(r.get("temperature_celsius")),
        "condition_text": (r.get("condition_text") or "").strip()[:100] or None,
        "humidity": _int(r.get("humidity")),
        "wind_kph": _float(r.get("wind_kph")),
        "wind_degree": _int(r.get("wind_degree")),
        "wind_direction": wd if wd in WIND_DIRECTIONS else None,
    }
    for csv_col, field in AIR_QUALITY_CSV_COLUMNS.items():
        conv = _int if field.endswith("index") else _float
        row["air_quality_" + field] = conv(r.get(csv_col))
    return row


class ImportService:
    BATCH = 5000

    def __init__(self, repo: WeatherRepository):
        self.repo = repo

    def import_csv(self, path: str, limit: int | None = None, progress=print) -> dict:
        if self.repo.stage() != "one_table":
            raise RuntimeError("Імпорт CSV виконується на етапі 1 (міграція 0001, усе в одній таблиці). "
                               f"Зараз схема на етапі: {self.repo.stage()}")
        with open(path, encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            missing = [c for c in REQUIRED_CSV_COLUMNS if c not in (reader.fieldnames or [])]
            if missing:
                raise ValueError(f"у CSV немає колонок: {missing}")
            total = skipped = read = 0
            batch = []
            for r in reader:
                if limit and read >= limit:
                    break
                read += 1
                row = parse_row(r)
                if row is None:
                    skipped += 1
                    continue
                batch.append(row)
                if len(batch) >= self.BATCH:
                    total += self.repo.insert_raw_rows(batch)
                    batch = []
                    progress(f"  імпортовано {total} рядків...")
            if batch:
                total += self.repo.insert_raw_rows(batch)
        return {"imported": total, "skipped": skipped, "csv_columns_total": len(reader.fieldnames)}


class AirQualityService:
    def __init__(self, repo: WeatherRepository):
        self.repo = repo

    def fill_go_outside(self) -> int:
        if self.repo.stage() != "split+go_outside":
            raise RuntimeError("Колонка should_go_outside з'являється після міграції 0003.")
        return self.repo.fill_go_outside(go_outside_sql())


class WeatherService:
    def __init__(self, repo: WeatherRepository):
        self.repo = repo

    def report(self, country: str, day: date, location: str | None = None) -> str:
        found = self.repo.find(country, day, location)
        if not found:
            hint = self.repo.dates_for(country)
            msg = f"Немає даних для {country} на {day}."
            if hint:
                msg += " Є дати: " + ", ".join(d.isoformat() for d in hint)
            return msg
        lines = []
        for w in found:
            aq = w.air_quality
            verdict = {True: "ТАК", False: "НІ", None: "невідомо"}[aq.should_go_outside if aq else None]
            lines += [
                f"=== {w.country}, {w.location_name}, {w.last_updated} ===",
                f"Погода:       {w.condition_text}, {w.temperature_celsius} °C, вологість {w.humidity}%",
                f"Вітер:        {w.wind_kph} км/год, {w.wind_degree}° ({w.wind_direction})",
                f"Схід сонця:   {w.sunrise.strftime('%H:%M') if w.sunrise else '—'}",
            ]
            if aq:
                lines += [
                    "Стан повітря:",
                    f"  CO {aq.carbon_monoxide}, O3 {aq.ozone}, NO2 {aq.nitrogen_dioxide}, SO2 {aq.sulphur_dioxide}",
                    f"  PM2.5 {aq.pm2_5}, PM10 {aq.pm10}, US EPA index {aq.us_epa_index}, GB DEFRA index {aq.gb_defra_index}",
                    f"Чи варто виходити на вулицю: {verdict}",
                ]
            lines.append("")
        return "\n".join(lines)
