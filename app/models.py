"""SQLAlchemy ORM models.

Two tables:
  company            - one canonical entity (deduplicated / resolved)
  company_source     - raw field values from each upstream source, with
                       per-field provenance and confidence. This is the
                       core of a KYB data API: never flatten sources away.
"""
from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Float, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class Company(Base):
    __tablename__ = "company"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    registration_number: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )
    jurisdiction: Mapped[str] = mapped_column(String(32), default="CN")
    status: Mapped[str] = mapped_column(String(32), default="active")
    risk_level: Mapped[str] = mapped_column(String(16), default="low")

    sources: Mapped[list[CompanySource]] = relationship(
        back_populates="company",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class CompanySource(Base):
    __tablename__ = "company_source"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("company.id"))
    source_name: Mapped[str] = mapped_column(String(64), nullable=False)
    field_name: Mapped[str] = mapped_column(String(64), nullable=False)
    field_value: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    fetched_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC))

    company: Mapped[Company] = relationship(back_populates="sources")


Index("ix_company_source_lookup", CompanySource.company_id, CompanySource.field_name)
