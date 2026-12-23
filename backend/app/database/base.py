"""SQLAlchemy declarative base and portable UUID/JSONB column types."""

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import JSON, DateTime, TypeDecorator, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class JSONBType(TypeDecorator):
    """Uses PostgreSQL JSONB when running on Postgres and JSON elsewhere (e.g. SQLite tests)."""

    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect: Any) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(JSONB(astext_type=None))
        return dialect.type_descriptor(JSON())


class Base(DeclarativeBase):
    """Declarative base for all platform ORM models."""

    type_annotation_map = {
        dict[str, Any]: JSONBType,
        list[Any]: JSONBType,
        UUID: Uuid(as_uuid=True),
        datetime: DateTime(timezone=True),
    }


def generate_uuid() -> UUID:
    return uuid4()
