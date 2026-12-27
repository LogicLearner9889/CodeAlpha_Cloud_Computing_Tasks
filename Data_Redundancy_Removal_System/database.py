"""Tables and connection. Uses a cloud database when DATABASE_URL is set."""
import os
from sqlalchemy import (Column, DateTime, Float, Integer, MetaData, String, Table,
                        create_engine, func)

metadata = MetaData()


def person_columns():
    return [Column("id", Integer, primary_key=True),
            Column("name", String(100), nullable=False),
            Column("email", String(254), nullable=False, unique=True),
            Column("phone", String(10), nullable=False, index=True),
            Column("name_key", String(100), nullable=False, index=True),
            Column("created_at", DateTime, server_default=func.now())]


records = Table("records", metadata, *person_columns())
reviews = Table("reviews", metadata, *person_columns(),
                Column("reason", String(200)), Column("score", Float))
audit = Table("audit", metadata, Column("id", Integer, primary_key=True),
              Column("status", String(20), nullable=False),
              Column("detail", String(300)),
              Column("created_at", DateTime, server_default=func.now()))


def make_engine(url=None):
    url = url or os.getenv("DATABASE_URL", "sqlite:///data.db")
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url[len(prefix):]
    engine = create_engine(url, pool_pre_ping=True)
    metadata.create_all(engine)
    return engine
