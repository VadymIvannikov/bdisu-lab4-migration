"""Шар даних: ORM-модель (SQLAlchemy) — опис структури БД у коді.

Модель відповідає кінцевому стану схеми (після всіх міграцій):
  weather      — основні погодні дані;
  air_quality  — стан повітря (варіант 2), винесений в окрему таблицю, 1:1 з weather.

З ~40 колонок датасету в ORM описані лише потрібні: завантажувати можна весь CSV,
а в БД і в модель потрапляє тільки те, що описано.
"""
import enum
from datetime import date, time

from sqlalchemy import (Boolean, Date, Double, Enum, ForeignKey, Index, Integer,
                        String, Time)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class WindDirection(str, enum.Enum):
    N = "N"; NNE = "NNE"; NE = "NE"; ENE = "ENE"
    E = "E"; ESE = "ESE"; SE = "SE"; SSE = "SSE"
    S = "S"; SSW = "SSW"; SW = "SW"; WSW = "WSW"
    W = "W"; WNW = "WNW"; NW = "NW"; NNW = "NNW"


WIND_DIRECTIONS = [d.value for d in WindDirection]


class Weather(Base):
    __tablename__ = "weather"
    __table_args__ = (Index("ix_weather_country_date", "country", "last_updated"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    country: Mapped[str] = mapped_column(String(100))                       # текстова
    location_name: Mapped[str | None] = mapped_column(String(100))
    last_updated: Mapped[date] = mapped_column(Date)                       # дата
    sunrise: Mapped[time | None] = mapped_column(Time, nullable=True)      # час
    temperature_celsius: Mapped[float | None] = mapped_column(Double)
    condition_text: Mapped[str | None] = mapped_column(String(100))
    humidity: Mapped[int | None] = mapped_column(Integer)
    wind_kph: Mapped[float | None] = mapped_column(Double)                    # дробне число
    wind_degree: Mapped[int | None] = mapped_column(Integer)                 # ціле число
    wind_direction: Mapped[WindDirection | None] = mapped_column(            # enumeration
        Enum(*WIND_DIRECTIONS, name="wind_direction"), nullable=True)

    air_quality: Mapped["AirQuality | None"] = relationship(back_populates="weather", uselist=False)


class AirQuality(Base):
    __tablename__ = "air_quality"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    weather_id: Mapped[int] = mapped_column(ForeignKey("weather.id", ondelete="CASCADE"), unique=True)
    carbon_monoxide: Mapped[float | None] = mapped_column(Double)
    ozone: Mapped[float | None] = mapped_column(Double)
    nitrogen_dioxide: Mapped[float | None] = mapped_column(Double)
    sulphur_dioxide: Mapped[float | None] = mapped_column(Double)
    pm2_5: Mapped[float | None] = mapped_column(Double)
    pm10: Mapped[float | None] = mapped_column(Double)
    us_epa_index: Mapped[int | None] = mapped_column(Integer)
    gb_defra_index: Mapped[int | None] = mapped_column(Integer)
    should_go_outside: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    weather: Mapped[Weather] = relationship(back_populates="air_quality")


# назви колонок стану повітря: як у CSV -> як у БД (етап 1, все в таблиці weather)
AIR_QUALITY_CSV_COLUMNS = {
    "air_quality_Carbon_Monoxide": "carbon_monoxide",
    "air_quality_Ozone": "ozone",
    "air_quality_Nitrogen_dioxide": "nitrogen_dioxide",
    "air_quality_Sulphur_dioxide": "sulphur_dioxide",
    "air_quality_PM2.5": "pm2_5",
    "air_quality_PM10": "pm10",
    "air_quality_us-epa-index": "us_epa_index",
    "air_quality_gb-defra-index": "gb_defra_index",
}
AIR_QUALITY_FIELDS = list(AIR_QUALITY_CSV_COLUMNS.values())
