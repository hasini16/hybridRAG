"""SQLAlchemy declarative base for GroundTruth RAG."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all ORM models."""
