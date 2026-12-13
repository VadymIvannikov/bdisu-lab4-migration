"""Alembic: одне й те саме дерево міграцій накочується і на PostgreSQL, і на MySQL."""
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

from weather_app.config import database_url
from weather_app.models import Base

config = context.config
if config.config_file_name and not config.attributes.get("skip_logging"):
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def current_db() -> str:
    # з командного рядка: alembic -x db=mysql upgrade head; з коду: config.attributes["db"]
    return config.attributes.get("db") or context.get_x_argument(as_dictionary=True).get("db", "pg")


def run_migrations_offline():
    context.configure(url=database_url(current_db()), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    engine = create_engine(database_url(current_db()))
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
