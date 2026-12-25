"""Load sample companies, challenges and accounts for local development: python -m app.seed

Every organization, person and figure in the sample is invented.
"""

import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select

from app.ai.index import index
from app.core.config import settings
from app.core.db import SessionLocal
from app.core.security import hash_password
from app.models import Challenge, Organization, OrganizationMember, Proposal, User
from app.routes.organizations import slugify

if settings.production or not settings.seed_password:
    sys.exit("Sample data needs a non-production ENVIRONMENT and a SEED_PASSWORD.")

now = datetime.now(UTC)
password = hash_password(settings.seed_password)


def person(name: str, email: str, role: str = "contributor", skills: list[str] | None = None) -> User:
    return User(full_name=name, email=email, password_hash=password, role=role, skills=skills or [],
                email_verified_at=now, adult_confirmed_at=now)


with SessionLocal() as db:
    if db.scalar(select(User.id).limit(1)):
        sys.exit("The database already has accounts, so nothing was added.")

    ira = person("Ira Menon", "contributor@oblivion.example", skills=["Python", "Signal processing"])
    tomas = person("Tomas Reyes", "tomas@oblivion.example", skills=["Lean manufacturing", "CAD"])
    db.add_all([ira, tomas, person("Admin", "admin@oblivion.example", "admin")])

    companies: dict[str, tuple[Organization, User]] = {}

    def company(name: str, industry: str, status: str = "verified") -> tuple[Organization, User]:
        if name not in companies:
            slug = slugify(name)
            email = "company" if name == "Kaveri Precision Works" else slug
            owner = person(f"{name} team", f"{email}@oblivion.example")
            organization = Organization(name=name, slug=slug, industry=industry, website=f"{slug}.example",
                                        verification_status=status)
            db.add_all([owner, organization])
            db.flush()
            db.add(OrganizationMember(organization_id=organization.id, user_id=owner.id, member_role="owner"))
            companies[name] = organization, owner
        return companies[name]

    challenges = []
    for i, item in enumerate(json.loads((Path(__file__).parent / "seed.json").read_text("utf-8"))):
        organization, owner = company(item.pop("org"), item["industry"])
        challenges.append(Challenge(**item, slug=slugify(item["title"]), organization_id=organization.id,
                                    created_by=owner.id, published_at=now - timedelta(days=i)))
    db.add_all(challenges)
    company("Brandt Foundry", "Metals", "pending")
    company("Clearwell Filtration", "Water", "pending")
    db.flush()
    for challenge in challenges:
        index(db, challenge)

    by_title = {c.title: c.id for c in challenges}
    db.add_all([
        Proposal(
            challenge_id=by_title["Hear a spindle bearing fail two weeks early"], contributor_id=ira.id,
            title="Envelope analysis on a local PC",
            approach="Demodulate the 10 kHz signal around the housing resonance, then track energy at each bearing "
                     "defect frequency. A fixed threshold per machine keeps it explainable to the maintenance team.",
            skills=["Python", "Signal processing"], estimated_timeline="6 weeks",
            assumptions="Spindle speed is logged or can be estimated from the signal.",
        ),
        Proposal(
            challenge_id=by_title["Halve changeover time on a stamping press"], contributor_id=tomas.id,
            title="Pre-staged die cart with quick clamps",
            approach="Code the six videos into internal and external steps, then move die heating, bolt sorting and "
                     "lifting gear checks to before the stop.",
            skills=["Lean manufacturing", "CAD"], estimated_timeline="4 weeks",
            assumptions="A cart fits between the press and the die rack.",
        ),
    ])
    db.commit()
    print(f"Added {len(challenges)} challenges and {len(companies)} companies.")
