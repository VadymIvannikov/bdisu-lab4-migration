"""Етап 3: булева колонка «Чи варто виходити на вулицю» в таблиці air_quality.

Колонка додається без значення за замовчуванням (NULL = ще не пораховано).
Заповнює її сервісний шар застосунку (weather_app/services.py, AirQualityService),
бо правило — це бізнес-логіка, а не структура БД.

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("air_quality", sa.Column("should_go_outside", sa.Boolean, nullable=True))


def downgrade():
    op.drop_column("air_quality", "should_go_outside")
