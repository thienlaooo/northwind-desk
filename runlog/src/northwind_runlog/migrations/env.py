from alembic import context
from northwind_runlog.storage import Base
from sqlalchemy.engine import Engine

engine: Engine = context.config.attributes["engine"]
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
