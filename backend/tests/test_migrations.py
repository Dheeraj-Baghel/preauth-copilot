from alembic import command
from preauth_backend.cli import alembic_config


def test_migrations_build_the_schema_the_models_describe(tmp_path):
    config = alembic_config(f"sqlite:///{tmp_path}/migrated.db")
    command.upgrade(config, "head")
    command.check(config)  # fails if the models and the migrations have drifted apart
