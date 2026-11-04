import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

import app.models  # noqa: F401  # register all models on the metadata
from alembic import context
from app.core.config import settings
from app.db.base import Base

config = context.config
# Migrations must run with the privileged migration role, never the restricted
# runtime role used to serve application requests.
config.set_main_option(
    "sqlalchemy.url", settings.migration_database_url.replace("%", "%%")
)
# The RLS migration grants the policy role to this runtime role. Set it
# explicitly so the grant never falls back to the migration/admin account.
if settings.database_runtime_role:
    os.environ.setdefault("DATABASE_RUNTIME_ROLE", settings.database_runtime_role)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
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
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
