import pytest

from auth.auth import verify_password
from models.basemodel import Admin
from bootstrap_admin import create_initial_admin


def test_create_initial_admin_hashes_password_and_normalizes_email(db):
    admin = create_initial_admin(
        db,
        name="Initial Admin",
        email="  ADMIN@example.com ",
        password="a-strong-admin-password",
    )

    assert admin.email == "admin@example.com"
    assert admin.password != "a-strong-admin-password"
    assert verify_password("a-strong-admin-password", admin.password)


def test_initial_admin_bootstrap_refuses_if_an_admin_exists(db):
    db.add(Admin(
        name="Existing Admin",
        email="existing@example.com",
        password="already-hashed",
    ))
    db.commit()

    with pytest.raises(ValueError, match="An administrator already exists"):
        create_initial_admin(
            db,
            name="Second Admin",
            email="second@example.com",
            password="another-strong-admin-password",
        )

    assert db.query(Admin).count() == 1


@pytest.mark.parametrize("name,email,password", [
    ("", "admin@example.com", "a-strong-admin-password"),
    ("Admin", "", "a-strong-admin-password"),
    ("Admin", "admin@example.com", "short"),
])
def test_initial_admin_bootstrap_rejects_invalid_input(db, name, email, password):
    with pytest.raises(ValueError):
        create_initial_admin(db, name=name, email=email, password=password)

def test_concurrent_initial_admin_bootstrap_creates_only_one_admin(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from conftest import original_create_engine as create_engine
    from sqlalchemy.orm import sessionmaker

    from models.basemodel import Base

    database_path = tmp_path / "bootstrap-race.sqlite"
    race_engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={"check_same_thread": False, "timeout": 10},
    )
    Base.metadata.create_all(bind=race_engine)
    RaceSession = sessionmaker(bind=race_engine, autoflush=False, autocommit=False)
    start_together = Barrier(2)

    def attempt(name, email):
        with RaceSession() as session:
            start_together.wait(timeout=5)
            try:
                create_initial_admin(
                    session,
                    name=name,
                    email=email,
                    password="a-strong-admin-password",
                )
                return "created"
            except ValueError as exc:
                if "An administrator already exists" not in str(exc):
                    raise
                return "already-exists"

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(
                lambda item: attempt(*item),
                [
                    ("Admin One", "one@example.com"),
                    ("Admin Two", "two@example.com"),
                ],
            ))

        assert sorted(results) == ["already-exists", "created"]
        with RaceSession() as session:
            assert session.query(Admin).count() == 1
    finally:
        race_engine.dispose()
