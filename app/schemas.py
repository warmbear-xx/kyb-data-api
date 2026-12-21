"""Pydantic v2 request / response schemas.

Response models deliberately include `sources` and `confidence` per field:
this is what makes an API consumable by an AI Agent - the caller can see
where a value came from and decide whether to trust it.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SourceFact(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source_name: str
    field_name: str
    field_value: str
    confidence: float = Field(ge=0.0, le=1.0)
    fetched_at: datetime


class CompanyDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    registration_number: str
    jurisdiction: str
    status: str
    risk_level: str
    sources: list[SourceFact] = Field(default_factory=list)


class CompanySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    registration_number: str
    jurisdiction: str
    status: str
    risk_level: str
    match_confidence: float = Field(ge=0.0, le=1.0)


class SearchResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[CompanySummary]


class EnrichRequest(BaseModel):
    """Batch lookup - the shape an LLM tool call would send."""

    identifiers: list[str] = Field(
        ..., min_length=1, max_length=100,
        description="Registration numbers or company names, max 100 per call.",
    )
    include_sources: bool = False

    @field_validator("identifiers")
    @classmethod
    def strip_and_drop_empty(cls, values: list[str]) -> list[str]:
        cleaned = [v.strip() for v in values if v and v.strip()]
        if not cleaned:
            raise ValueError("identifiers must contain at least one non-empty value")
        return cleaned


class EnrichHit(BaseModel):
    identifier: str
    found: bool
    company: CompanyDetail | None = None
    error: str | None = None


class EnrichResponse(BaseModel):
    requested: int
    matched: int
    results: list[EnrichHit]


class HealthResponse(BaseModel):
    status: Literal["ok"]
    environment: str
