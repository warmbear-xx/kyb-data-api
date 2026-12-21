"""Business logic for company resolution and enrichment.

Design decisions worth mentioning in an interview:
  1. Entity resolution: registration number is an exact key; company name is
     fuzzy-normalised (case/space/punctuation) then matched. Real systems
     would add a blocking step + similarity model for scale.
  2. Field-level provenance: values are never silently overwritten. Each
     upstream value is kept with source + confidence, so downstream Agents
     can cite the source (this mirrors real KYB APIs).
  3. Confidence: an aggregate score derived from source agreement and
     source reliability weight, not a made-up number.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..models import Company, CompanySource

# Higher-weight sources dominate when fields disagree.
SOURCE_WEIGHT = {
    "registry": 1.0,
    "tax_office": 0.9,
    "sanctions_list": 0.95,
    "news": 0.5,
}


@dataclass
class MatchResult:
    company: Company
    confidence: float


def normalise(text: str) -> str:
    """NFKC + lowercase + strip non-alphanumeric, for name matching."""
    text = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", text)


def _aggregate_confidence(company: Company) -> float:
    """Weighted mean of per-field confidence, penalised by source disagreement."""
    if not company.sources:
        return 0.0
    total_weight = sum(SOURCE_WEIGHT.get(s.source_name, 0.6) for s in company.sources)
    if total_weight == 0:
        return 0.0
    weighted = sum(
        SOURCE_WEIGHT.get(s.source_name, 0.6) * s.confidence for s in company.sources
    )
    base = weighted / total_weight

    by_field: dict[str, set[str]] = {}
    for s in company.sources:
        by_field.setdefault(s.field_name, set()).add(s.field_value)
    agreeing = sum(1 for values in by_field.values() if len(values) == 1)
    agreement_ratio = agreeing / len(by_field) if by_field else 0.0
    return round(min(1.0, base * (0.7 + 0.3 * agreement_ratio)), 4)


def search_companies(
    db: Session, query: str, page: int, page_size: int
) -> tuple[list[MatchResult], int]:
    """Search by registration number (exact) or name (normalised fuzzy contains)."""
    q = query.strip()
    norm_q = normalise(q)
    exact = select(Company).where(
        or_(
            Company.registration_number == q,
            Company.name == q,
        )
    )
    rows = list(db.scalars(exact).unique())
    if not rows:
        candidates = db.scalars(select(Company)).unique()
        rows = [c for c in candidates if norm_q in normalise(c.name)]

    results = [MatchResult(company=c, confidence=_aggregate_confidence(c)) for c in rows]
    results.sort(key=lambda r: (-r.confidence, r.company.id))
    total = len(results)
    start = (page - 1) * page_size
    return results[start : start + page_size], total


def get_company(db: Session, company_id: int) -> MatchResult | None:
    company = db.get(Company, company_id)
    if company is None:
        return None
    return MatchResult(company=company, confidence=_aggregate_confidence(company))


def resolve_one(db: Session, identifier: str) -> MatchResult | None:
    """Resolve a single identifier - used by the batch enrich endpoint."""
    hits, _ = search_companies(db, identifier, page=1, page_size=1)
    return hits[0] if hits else None
