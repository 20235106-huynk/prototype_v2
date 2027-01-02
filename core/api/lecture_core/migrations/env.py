"""Cách Alembic nối vào cơ sở dữ liệu. Bảng mới phải được import ở đây."""

from alembic import context
from sqlalchemy import create_engine, text

from lecture_core.accounts import models as _accounts  # noqa: F401
from lecture_core.config import load_settings
from lecture_core.db import Base

engine = create_engine(load_settings().database_url)
with engine.connect() as connection:
    # Hai máy cùng nâng cấp thì một máy đợi.
    connection.execute(text("SELECT pg_advisory_lock(3, 0)"))
    connection.commit()
    # Mỗi file một giao dịch: lỗi ở file nào thì các file trước vẫn giữ.
    context.configure(
        connection=connection, target_metadata=Base.metadata, transaction_per_migration=True
    )
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
