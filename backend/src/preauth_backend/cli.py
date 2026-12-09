"""Command line: uv run python -m preauth_backend.cli {migrate,seed,worker}"""

import argparse
import logging
from pathlib import Path

from alembic.config import Config
from sqlalchemy import select

from alembic import command

from .config import get_settings
from .db import get_session_factory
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


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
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
    args = parser.parse_args()

    if args.command == "migrate":
        migrate()
    elif args.command == "seed":
        seed(args.verify_policies)
    else:
        from .worker import run_forever

        run_forever()


if __name__ == "__main__":
    main()
