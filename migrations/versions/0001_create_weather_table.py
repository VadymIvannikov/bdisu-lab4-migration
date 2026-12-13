"""Етап 1: одна таблиця weather — усі вибрані колонки в одній купі, включно зі станом повітря.

Revision ID: 0001
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

WIND_DIRECTIONS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                   "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
AIR_QUALITY = [("carbon_monoxide", sa.Double), ("ozone", sa.Double), ("nitrogen_dioxide", sa.Double),
               ("sulphur_dioxide", sa.Double), ("pm2_5", sa.Double), ("pm10", sa.Double),
               ("us_epa_index", sa.Integer), ("gb_defra_index", sa.Integer)]


def upgrade():
    op.create_table(
        "weather",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("country", sa.String(100), nullable=False),            # текст
        sa.Column("location_name", sa.String(100)),
        sa.Column("last_updated", sa.Date, nullable=False),              # дата
        sa.Column("sunrise", sa.Time),                                   # час
        sa.Column("temperature_celsius", sa.Double),
        sa.Column("condition_text", sa.String(100)),
        sa.Column("humidity", sa.Integer),
        sa.Column("wind_kph", sa.Double),                                 # дробне
        sa.Column("wind_degree", sa.Integer),                            # ціле
        sa.Column("wind_direction", sa.Enum(*WIND_DIRECTIONS, name="wind_direction")),  # enum
        *[sa.Column("air_quality_" + name, typ) for name, typ in AIR_QUALITY],
    )
    op.create_index("ix_weather_country_date", "weather", ["country", "last_updated"])


def downgrade():
    op.drop_index("ix_weather_country_date", table_name="weather")
    op.drop_table("weather")
    if op.get_bind().dialect.name == "postgresql":
        sa.Enum(name="wind_direction").drop(op.get_bind(), checkfirst=True)
