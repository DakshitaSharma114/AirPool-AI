"""Alembic runs migrations against the database from app/config.py (or an explicit URL)."""
from alembic import context
from sqlalchemy import create_engine, pool

from app.config import settings

config = context.config
url = config.get_main_option("sqlalchemy.url") or settings.database_url

if context.is_offline_mode():
    context.configure(url=url, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()
