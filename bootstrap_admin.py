"""Create the first administrator from a trusted backend-host shell.

Run after configuring database/.env and auth/.env:
    python bootstrap_admin.py

The command is one-time: it refuses to run after an administrator exists.
"""
from getpass import getpass

from sqlalchemy import text

from auth.auth import hash_password
from database.database import Session, engine
from models.basemodel import Admin, Base


def _lock_initial_admin_bootstrap(db) -> None:
    """Serialize bootstrap attempts across processes on supported databases."""
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        # Transaction-scoped lock; released automatically on commit/rollback.
        db.execute(text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": 729184203})
    elif dialect == "sqlite":
        # Acquire the write reservation before checking the empty admin table.
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")
    else:
        raise RuntimeError(
            f"Initial-admin bootstrap locking is not supported for {dialect!r}."
        )


def create_initial_admin(db, *, name: str, email: str, password: str) -> Admin:
    """Create the first administrator; never expose this operation as an API."""
    name = name.strip()
    email = email.strip().lower()
    if not name or not email:
        raise ValueError("Name and email are required.")
    if len(password) < 12:
        raise ValueError("Administrator passwords must be at least 12 characters.")

    try:
        # Lock before checking for an existing administrator, preventing two
        # concurrent bootstrap processes from both creating the first account.
        _lock_initial_admin_bootstrap(db)
        if db.query(Admin).first():
            raise ValueError(
                "An administrator already exists. Sign in as an administrator "
                "and use POST /admin/register to add another."
            )

        admin = Admin(name=name, email=email, password=hash_password(password))
        db.add(admin)
        db.commit()
        db.refresh(admin)
        return admin
    except Exception:
        db.rollback()
        raise


def main() -> None:
    Base.metadata.create_all(bind=engine)
    name = input("Administrator name: ").strip()
    email = input("Administrator email: ").strip()
    password = getpass("Administrator password (12+ characters): ")
    confirmation = getpass("Confirm password: ")
    if password != confirmation:
        raise SystemExit("Passwords do not match.")

    db = Session()
    try:
        admin = create_initial_admin(db, name=name, email=email, password=password)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    finally:
        db.close()

    print(f"Initial administrator created for {admin.email}.")


if __name__ == "__main__":
    main()
