"""Command line: uv run python -m preauth_backend.cli {migrate,seed,worker}"""

import argparse
from pathlib import Path

from alembic.config import Config
from sqlalchemy import select, text

from alembic import command

from . import observability
from .config import get_settings
from .db import get_engine, get_session_factory
from .models import Role, User
from .seed import seed_members, seed_policies, seed_users

BACKEND_DIR = Path(__file__).resolve().parents[2]


def alembic_config(database_url: str | None = None) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    if database_url:
        config.attributes["database_url"] = database_url
    return config


def migrate() -> None:
    command.upgrade(alembic_config(), "head")
    lock_tables()


def lock_tables() -> None:
    """On Postgres, switch on row-level security for every table, with no rules. Hosted
    databases such as Supabase also publish the tables through their own web API; with
    this on, that API can read nothing. This app connects as the owner and is unaffected."""
    engine = get_engine()
    if engine.dialect.name != "postgresql":
        return
    with engine.begin() as connection:
        tables = connection.execute(
            text("select tablename from pg_tables where schemaname = current_schema()")
        ).scalars()
        for table in tables:
            connection.execute(text(f'alter table "{table}" enable row level security'))


def seed(verify_policies: bool) -> None:
    with get_session_factory()() as session:
        users = seed_users(session)
        admin = session.scalar(select(User).where(User.role == Role.ADMIN))
        policies = seed_policies(
            session, get_settings().reference_dir, verified_by=admin if verify_policies else None
        )
        members = seed_members(session, get_settings().reference_dir)
        session.commit()
    print(f"added {users} users, {policies} policies and {members} members")


def load_samples(case_ids: list[str]) -> None:
    """Upload synthetic cases as a hospital desk would: pre-authorisation, then discharge."""
    import hashlib
    import json

    from . import cases
    from .config import REPO_ROOT
    from .models import Stage
    from .storage import get_storage
    from .uploads import CheckedUpload

    settings = get_settings()
    with get_session_factory()() as session:
        desk = session.scalar(select(User).where(User.role == Role.HOSPITAL_DESK))
        if desk is None:
            raise SystemExit("Run the seed command first.")
        for case_id in case_ids:
            roots = [REPO_ROOT / "data" / d / case_id for d in ("generated/cases", "samples")]
            root = next((r for r in roots if (r / "truth.json").exists()), None)
            if root is None:
                raise SystemExit(f"No documents for {case_id}")
            truth = json.loads((root / "truth.json").read_text(encoding="utf-8"))
            case = None
            for stage in (Stage.PRE_AUTH, Stage.DISCHARGE):
                files = [
                    CheckedUpload(
                        name.split("/")[-1],
                        "application/pdf",
                        ".pdf",
                        data := (root / name).read_bytes(),
                        hashlib.sha256(data).hexdigest(),
                    )
                    for name, document in truth["documents"].items()
                    if document["stage"] == stage.value
                    and document["role"] == "hospital_submission"
                ]
                if case is None:
                    case = cases.create_case(session, get_storage(), settings, stage, files, desk)
                else:
                    cases.create_submission(
                        session, get_storage(), settings, case, stage, files, desk
                    )
                session.commit()
            print(f"{case_id} uploaded as {case.ref}")


def main() -> None:
    observability.setup_logging(get_settings())
    observability.setup_error_tracking(get_settings())
    parser = argparse.ArgumentParser(prog="preauth_backend.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate", help="create or update the database tables")
    seed_parser = commands.add_parser("seed", help="add development users and reference policies")
    seed_parser.add_argument(
        "--verify-policies",
        action="store_true",
        help="mark the seeded policy rules as confirmed (demo data only)",
    )
    commands.add_parser("worker", help="run the background worker")
    samples = commands.add_parser("load-samples", help="upload synthetic cases for a demo")
    samples.add_argument("case_ids", nargs="+", help="for example PA-001 PA-007")
    args = parser.parse_args()

    if args.command == "migrate":
        migrate()
    elif args.command == "seed":
        seed(args.verify_policies)
    elif args.command == "load-samples":
        load_samples(args.case_ids)
    else:
        from .worker import run_forever

        run_forever()


if __name__ == "__main__":
    main()
