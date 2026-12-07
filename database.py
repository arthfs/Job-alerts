import os
from datetime import datetime

from sqlalchemy import DateTime, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Jobs(Base):
    __tablename__ = "jobs"

    url: Mapped[str] = mapped_column(String(500), primary_key=True)
    description: Mapped[str] = mapped_column(Text)


class JobAlert(Base):
    __tablename__ = "job_alerts"

    url: Mapped[str] = mapped_column(String(500), primary_key=True)
    company: Mapped[str] = mapped_column(String(500))
    role: Mapped[str] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


def create_database():
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise ValueError("DATABASE_URL is required")
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    return engine
