from alembic import context

from server import models  # noqa: F401  (registers tables)
from server.db import Base, engine

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
