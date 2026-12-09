"""Starting data: development users and the policies in data/reference."""

import json
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Member, Policy, Role, User, utcnow

DEV_USERS = [
    ("officer@example.test", "Meera Officer", Role.MEDICAL_OFFICER),
    ("supervisor@example.test", "Arun Supervisor", Role.SUPERVISOR),
    ("admin@example.test", "Nisha Admin", Role.ADMIN),
    ("desk@example.test", "Hospital Desk", Role.HOSPITAL_DESK),
]


def seed_users(session: Session) -> int:
    added = 0
    for email, name, role in DEV_USERS:
        if session.scalar(select(User).where(User.email == email)) is None:
            session.add(User(email=email, name=name, role=role))
            added += 1
    session.flush()
    return added


def seed_policies(session: Session, reference_dir: Path, *, verified_by: User | None = None) -> int:
    """Load policy rules files. They stay unverified unless `verified_by` is given."""
    added = 0
    for path in sorted((reference_dir / "policies").glob("*.rules.json")):
        rules = json.loads(path.read_text(encoding="utf-8"))
        if session.get(Policy, rules["policy_id"]) is not None:
            continue
        wording = path.with_name(path.name.replace(".rules.json", ".pdf"))
        session.add(
            Policy(
                id=rules["policy_id"],
                insurer=rules["insurer"],
                product=rules["product"],
                rules=rules,
                wording_path=str(wording.relative_to(reference_dir)) if wording.exists() else None,
                rules_verified_at=utcnow() if verified_by else None,
                rules_verified_by=verified_by.id if verified_by else None,
            )
        )
        added += 1
    session.flush()
    return added


def seed_members(session: Session, reference_dir: Path) -> int:
    """Load the synthetic member records an insurer would already hold."""
    added = 0
    records = json.loads((reference_dir / "members.json").read_text(encoding="utf-8"))
    for record in records["members"]:
        if session.get(Member, record["member_id"]) is not None:
            continue
        session.add(
            Member(
                member_id=record["member_id"],
                policy_id=record["policy_id"],
                policy_number=record["policy_number"],
                name=record["patient_name"],
                birth_date=date.fromisoformat(record["birth_date"]),
                continuous_since=date.fromisoformat(record["continuous_since"]),
                valid_from=date.fromisoformat(record["valid_from"]),
                valid_through=date.fromisoformat(record["valid_through"]),
                age_at_enrolment=record["age_at_enrolment"],
                used_paise=round(record["used_inr"] * 100),
                declared_ped=record["declared_ped"],
            )
        )
        added += 1
    session.flush()
    return added
