"""Provision the first SkillSyncAI administrator from a trusted server shell.

Run from the repository root after configuring DATABASE_URL and auth settings:
    python -m scripts.create_admin
"""
from getpass import getpass

from auth.auth import hash_password
from database.database import Session, engine
from models.basemodel import Admin, Base


def create_initial_admin(db, *, name: str, email: str, password: str) -> Admin:
    """Create the first administrator; never expose this operation as an API."""
    name = name.strip()
    email = email.strip().lower()
    if not name or not email:
        raise ValueError("Name and email are required.")
    if len(password) < 12:
        raise ValueError("Administrator passwords must be at least 12 characters.")
    if db.query(Admin).first():
        raise ValueError(
            "An administrator already exists. Sign in as an administrator "
            "and use POST /admin/register to add another."
        )

    admin = Admin(name=name, email=email, password=hash_password(password))
    db.add(admin)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(admin)
    return admin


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
        admin = create_initial_admin(
            db, name=name, email=email, password=password
        )
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    finally:
        db.close()

    print(f"Initial administrator created for {admin.email}.")


if __name__ == "__main__":
    main()
