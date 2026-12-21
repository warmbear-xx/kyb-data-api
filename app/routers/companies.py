"""Company data endpoints.

All endpoints require an API key. Response models are declared explicitly so
FastAPI generates accurate OpenAPI docs - this is our "接口文档" deliverable.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from ..auth import verify_api_key
from ..database import get_db
from ..errors import NotFoundError
from ..schemas import (
    CompanyDetail,
    EnrichHit,
    EnrichRequest,
    EnrichResponse,
    SearchResponse,
    SourceFact,
    CompanySummary,
)
from ..services.company_service import get_company, resolve_one, search_companies

router = APIRouter(prefix="/v1/companies", tags=["companies"])


def _to_detail(match) -> CompanyDetail:
    return CompanyDetail(
        id=match.company.id,
        name=match.company.name,
        registration_number=match.company.registration_number,
        jurisdiction=match.company.jurisdiction,
        status=match.company.status,
        risk_level=match.company.risk_level,
        sources=[
            SourceFact(
                source_name=s.source_name,
                field_name=s.field_name,
                field_value=s.field_value,
                confidence=s.confidence,
                fetched_at=s.fetched_at,
            )
            for s in match.company.sources
        ],
    )


@router.get(
    "",
    response_model=SearchResponse,
    summary="搜索企业",
    description="按注册号精确匹配或企业名称模糊匹配，返回带置信度的候选列表。",
)
def search(
    q: str = Query(..., min_length=1, max_length=100, description="注册号或企业名称"),
    page: int = Query(1, ge=1, description="页码，从 1 开始"),
    page_size: int = Query(10, ge=1, le=100, description="每页条数"),
    db: Session = Depends(get_db),
    _api_key: str = Depends(verify_api_key),
) -> SearchResponse:
    matches, total = search_companies(db, q, page, page_size)
    return SearchResponse(
        total=total,
        page=page,
        page_size=page_size,
        items=[
            CompanySummary(
                id=m.company.id,
                name=m.company.name,
                registration_number=m.company.registration_number,
                jurisdiction=m.company.jurisdiction,
                status=m.company.status,
                risk_level=m.company.risk_level,
                match_confidence=m.confidence,
            )
            for m in matches
        ],
    )


@router.get(
    "/{company_id}",
    response_model=CompanyDetail,
    summary="企业详情",
    description="返回企业主记录及逐字段的来源与置信度（字段级 provenance）。",
)
def detail(
    company_id: int,
    db: Session = Depends(get_db),
    _api_key: str = Depends(verify_api_key),
) -> CompanyDetail:
    match = get_company(db, company_id)
    if match is None:
        raise NotFoundError(f"Company {company_id} not found")
    return _to_detail(match)


@router.post(
    "/enrich",
    response_model=EnrichResponse,
    status_code=status.HTTP_200_OK,
    summary="批量核验（供 AI Agent 调用）",
    description=(
        "一次请求核验最多 100 个企业标识。即使部分失败也返回结构化结果，"
        "便于 Agent 分支处理，而不是整批 500。"
    ),
)
def enrich(
    payload: EnrichRequest,
    db: Session = Depends(get_db),
    _api_key: str = Depends(verify_api_key),
) -> EnrichResponse:
    results: list[EnrichHit] = []
    for identifier in payload.identifiers:
        try:
            match = resolve_one(db, identifier)
            if match is None:
                results.append(EnrichHit(identifier=identifier, found=False))
            else:
                results.append(
                    EnrichHit(
                        identifier=identifier,
                        found=True,
                        company=_to_detail(match),
                    )
                )
        except Exception as exc:  # isolate failures per identifier
            results.append(
                EnrichHit(identifier=identifier, found=False, error=type(exc).__name__)
            )
    return EnrichResponse(
        requested=len(payload.identifiers),
        matched=sum(1 for r in results if r.found),
        results=results,
    )
