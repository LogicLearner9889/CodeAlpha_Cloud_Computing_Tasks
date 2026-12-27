import os

from sqlalchemy import (Column, ForeignKey, Integer, MetaData, String, Table,
                        UniqueConstraint, create_engine)

meta = MetaData()
users = Table("users", meta, Column("id", Integer, primary_key=True),
              Column("name", String(80), nullable=False),
              Column("email", String(254), unique=True, nullable=False),
              Column("password", String(256), nullable=False),
              Column("role", String(10), nullable=False, default="rider"))
trips = Table("trips", meta, Column("id", Integer, primary_key=True),
              Column("origin", String(60), nullable=False),
              Column("destination", String(60), nullable=False),
              Column("departs", String(16), nullable=False),  # IST, YYYY-MM-DDTHH:MM
              Column("fare_paise", Integer, nullable=False),
              Column("seats", Integer, nullable=False))
bookings = Table("bookings", meta, Column("id", Integer, primary_key=True),
                 Column("code", String(32), unique=True, nullable=False),
                 Column("user_id", ForeignKey("users.id"), nullable=False, index=True),
                 Column("trip_id", ForeignKey("trips.id"), nullable=False),
                 Column("seat", Integer, nullable=False),
                 Column("price_paise", Integer, nullable=False),
                 Column("status", String(10), nullable=False, default="booked"),
                 Column("request_id", String(64), nullable=False),
                 UniqueConstraint("trip_id", "seat"),
                 UniqueConstraint("user_id", "request_id"))


def make_engine(url=None):
    url = url or os.getenv("DATABASE_URL")
    if not url:
        if os.getenv("K_SERVICE"):  # set by Cloud Run
            raise RuntimeError("DATABASE_URL is required in the cloud.")
        url = "sqlite:///bus.db"
    options = {"pool_pre_ping": True}
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url[len(prefix):]
    if url.startswith("postgresql"):
        options.update(pool_size=4, max_overflow=1)
    engine = create_engine(url, **options)
    meta.create_all(engine)
    return engine
