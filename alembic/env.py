import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context
from app.schema_guard import sync_database_url

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Derive a sync URL from DATABASE_URL: the app's engine is async, Alembic's is
# not. sync_database_url() names psycopg2 explicitly, because SQLAlchemy 2.1
# silently prefers psycopg 3 for a URL that names no driver.
db_url = os.environ.get(
    "DATABASE_URL",
    "postgresql://rental_automation:change_me@localhost:5432/rental_automation",
)

db_url = sync_database_url(db_url)
config.set_main_option("sqlalchemy.url", db_url)

# Import models so Alembic sees all tables when autogenerating migrations.
from app.db import models  # noqa: E402, F401
from app.db.session import Base  # noqa: E402

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
