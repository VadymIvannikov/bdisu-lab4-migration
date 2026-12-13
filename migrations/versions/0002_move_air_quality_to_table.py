"""Етап 2 (рефакторинг): колонки стану повітря переносяться в окрему таблицю air_quality.

Дані не втрачаються: спочатку створюється нова таблиця, потім дані копіюються
INSERT ... SELECT, і лише після цього старі колонки видаляються з weather.
downgrade робить зворотне: повертає колонки й копіює значення назад.

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

AIR_QUALITY = [("carbon_monoxide", sa.Double), ("ozone", sa.Double), ("nitrogen_dioxide", sa.Double),
               ("sulphur_dioxide", sa.Double), ("pm2_5", sa.Double), ("pm10", sa.Double),
               ("us_epa_index", sa.Integer), ("gb_defra_index", sa.Integer)]
NAMES = [n for n, _ in AIR_QUALITY]


def upgrade():
    # 1. нова таблиця, зв'язок 1:1 з weather
    op.create_table(
        "air_quality",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("weather_id", sa.Integer, sa.ForeignKey("weather.id", ondelete="CASCADE"),
                  nullable=False, unique=True),
        *[sa.Column(name, typ) for name, typ in AIR_QUALITY],
    )
    # 2. перенесення даних (той самий SQL працює і в PostgreSQL, і в MySQL)
    cols = ", ".join(NAMES)
    src = ", ".join("air_quality_" + n for n in NAMES)
    op.execute(f"INSERT INTO air_quality (weather_id, {cols}) SELECT id, {src} FROM weather")
    # 3. старі колонки більше не потрібні
    for n in NAMES:
        op.drop_column("weather", "air_quality_" + n)


def downgrade():
    for name, typ in AIR_QUALITY:
        op.add_column("weather", sa.Column("air_quality_" + name, typ))
    sets = ", ".join(f"air_quality_{n} = (SELECT a.{n} FROM air_quality a WHERE a.weather_id = weather.id)"
                     for n in NAMES)
    op.execute(f"UPDATE weather SET {sets}")
    op.drop_table("air_quality")
