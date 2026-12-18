"""Create the first administrator from a trusted backend-host shell.

Run after configuring database/.env and auth/.env:
    python bootstrap_admin.py

The script refuses to run if an administrator already exists.
"""
from getpass import getpass

from auth.auth import hash_password
from database.database import Session, engine
from models.basemodel import Admin, Base


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = Session()
    try:
        if db.query(Admin).first():
            raise SystemExit("An administrator already exists; bootstrap is disabled.")

        name = input("Administrator name: ").strip()
        email = input("Administrator email: ").strip().lower()
        password = getpass("Administrator password: ")
        confirmation = getpass("Confirm password: ")

        if not name or not email or not password:
            raise SystemExit("Name, email, and password are required.")
        if password != confirmation:
            raise SystemExit("Passwords do not match.")

        db.add(Admin(name=name, email=email, password=hash_password(password)))
        db.commit()
        print(f"Administrator account created for {email}.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
