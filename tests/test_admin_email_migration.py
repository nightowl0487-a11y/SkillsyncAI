import importlib.util
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "c41e7b2a9d10_admin_email_case_insensitive_unique.py"
)
SPEC = importlib.util.spec_from_file_location(
    "admin_email_case_insensitive_unique_migration", MIGRATION_PATH
)
MIGRATION = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MIGRATION)


def _admin_table(connection):
    connection.execute(
        sa.text(
            "CREATE TABLE admin ("
            "aid INTEGER PRIMARY KEY, "
            "name VARCHAR(50) NOT NULL, "
            "email VARCHAR(50) NOT NULL, "
            "password VARCHAR(100) NOT NULL)"
        )
    )


def test_migration_normalizes_existing_emails_and_adds_unique_index():
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        _admin_table(connection)
        connection.execute(
            sa.text(
                "INSERT INTO admin (aid, name, email, password) "
                "VALUES (1, 'Legacy', '  Legacy.Admin@Example.COM  ', 'hash')"
            )
        )

        with Operations.context(MigrationContext.configure(connection)):
            MIGRATION.upgrade()

        email = connection.execute(
            sa.text("SELECT email FROM admin WHERE aid = 1")
        ).scalar_one()
        assert email == "legacy.admin@example.com"

        with pytest.raises(sa.exc.IntegrityError):
            connection.execute(
                sa.text(
                    "INSERT INTO admin (aid, name, email, password) "
                    "VALUES (2, 'Duplicate', 'LEGACY.ADMIN@example.com', 'hash')"
                )
            )
    engine.dispose()


def test_migration_aborts_without_changing_duplicate_legacy_accounts():
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        _admin_table(connection)
        connection.execute(
            sa.text(
                "INSERT INTO admin (aid, name, email, password) VALUES "
                "(1, 'First', 'Admin@Example.com', 'hash'), "
                "(2, 'Second', ' admin@example.COM ', 'hash')"
            )
        )

        with Operations.context(MigrationContext.configure(connection)):
            with pytest.raises(RuntimeError, match="resolve duplicate normalized emails"):
                MIGRATION.upgrade()

        emails = connection.execute(
            sa.text("SELECT email FROM admin ORDER BY aid")
        ).scalars().all()
        assert emails == ["Admin@Example.com", " admin@example.COM "]
    engine.dispose()
