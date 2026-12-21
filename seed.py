"""Seed demo data so the API returns meaningful results out of the box.

Run: python seed.py
"""
from __future__ import annotations

from app.database import SessionLocal, init_db
from app.models import Company, CompanySource

DEMO_COMPANIES = [
    {
        "name": "深圳前海星辰科技有限公司",
        "registration_number": "91440300MA5EXAMPLE1",
        "jurisdiction": "CN",
        "status": "active",
        "risk_level": "low",
        "sources": [
            ("registry", "name", "深圳前海星辰科技有限公司", 1.0),
            ("registry", "status", "active", 1.0),
            ("tax_office", "status", "active", 0.95),
            ("registry", "legal_representative", "张伟", 0.99),
        ],
    },
    {
        "name": "StarBridge Trading Pte. Ltd.",
        "registration_number": "201912345K",
        "jurisdiction": "SG",
        "status": "active",
        "risk_level": "medium",
        "sources": [
            ("registry", "name", "StarBridge Trading Pte. Ltd.", 1.0),
            ("registry", "status", "active", 1.0),
            ("news", "adverse_media", "2025-11 供应链合规争议报道", 0.6),
            ("sanctions_list", "screening", "no match", 0.95),
        ],
    },
    {
        "name": "海南自贸港云链数据服务有限公司",
        "registration_number": "91460100MA5EXAMPLE2",
        "jurisdiction": "CN",
        "status": "inactive",
        "risk_level": "high",
        "sources": [
            ("registry", "name", "海南自贸港云链数据服务有限公司", 1.0),
            ("registry", "status", "inactive", 1.0),
            ("tax_office", "status", "active", 0.85),
            ("sanctions_list", "screening", "potential match: director PEP", 0.9),
        ],
    },
]


def seed() -> None:
    init_db()
    db = SessionLocal()
    try:
        existing = db.query(Company).count()
        if existing:
            print(f"DB already has {existing} companies; skip seeding.")
            return
        for item in DEMO_COMPANIES:
            company = Company(
                name=item["name"],
                registration_number=item["registration_number"],
                jurisdiction=item["jurisdiction"],
                status=item["status"],
                risk_level=item["risk_level"],
            )
            for source, field, value, confidence in item["sources"]:
                company.sources.append(
                    CompanySource(
                        source_name=source,
                        field_name=field,
                        field_value=value,
                        confidence=confidence,
                    )
                )
            db.add(company)
        db.commit()
        print(f"Seeded {len(DEMO_COMPANIES)} companies.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
