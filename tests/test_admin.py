import pytest

from auth.auth import hash_password
from models.basemodel import Admin
from sqlalchemy import func, text
from sqlalchemy.exc import IntegrityError


def _create_admin_and_login(client, db):
    db.add(Admin(
        name="Root Admin",
        email="root-admin@example.com",
        password=hash_password("root-admin-password"),
    ))
    db.commit()
    response = client.post("/admin/login", json={
        "email": "  ROOT-ADMIN@EXAMPLE.COM ",
        "password": "root-admin-password",
    })
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_admin_registration_requires_admin_role(client):
    response = client.post("/admin/register", json={
        "name": "Attacker",
        "email": "attacker@example.com",
        "password": "weak-password-123",
        "correct_password": "weak-password-123",
    })
    assert response.status_code == 401


def test_admin_registration_hashes_password(client, db):
    headers = _create_admin_and_login(client, db)
    response = client.post("/admin/register", headers=headers, json={
        "name": "Admin",
        "email": "  Admin@Example.COM  ",
        "password": "secure-admin-password",
        "correct_password": "secure-admin-password",
    })
    assert response.status_code == 201
    admin = db.query(Admin).filter(Admin.email == "admin@example.com").first()
    assert admin is not None
    assert admin.password != "secure-admin-password"
    assert admin.password.startswith("$pbkdf2-sha256$")


def test_admin_login_matches_legacy_mixed_case_email(client, db):
    db.add(Admin(
        name="Legacy Mixed Case Admin",
        email="Legacy.Admin@Example.COM",
        password=hash_password("legacy-admin-password"),
    ))
    db.commit()

    response = client.post("/admin/login", json={
        "email": "  LEGACY.ADMIN@example.com ",
        "password": "legacy-admin-password",
    })
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"


def test_admin_registration_rejects_duplicate_legacy_mixed_case_email(client, db):
    headers = _create_admin_and_login(client, db)
    db.add(Admin(
        name="Legacy Mixed Case Admin",
        email="Legacy.Duplicate@Example.COM",
        password=hash_password("legacy-admin-password"),
    ))
    db.commit()

    response = client.post("/admin/register", headers=headers, json={
        "name": "Duplicate Admin",
        "email": "legacy.duplicate@example.com",
        "password": "secure-admin-password",
        "correct_password": "secure-admin-password",
    })
    assert response.status_code == 409
    assert db.query(Admin).filter(
        func.lower(Admin.email) == "legacy.duplicate@example.com"
    ).count() == 1


def test_admin_login_migrates_legacy_plaintext_password(client, db):
    admin = Admin(
        name="Legacy Admin",
        email="legacy-admin@example.com",
        password="legacy-plaintext-password",
    )
    db.add(admin)
    db.commit()

    response = client.post("/admin/login", json={
        "email": "legacy-admin@example.com",
        "password": "legacy-plaintext-password",
    })
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"

    migrated_admin = db.query(Admin).filter(
        Admin.email == "legacy-admin@example.com"
    ).first()
    assert migrated_admin is not None
    assert migrated_admin.password != "legacy-plaintext-password"
    assert migrated_admin.password.startswith("$pbkdf2-sha256$")


def test_admin_login_rejects_invalid_password(client, db):
    db.add(Admin(
        name="Admin",
        email="admin-invalid@example.com",
        password="$pbkdf2-sha256$invalid-hash",
    ))
    db.commit()

    response = client.post("/admin/login", json={
        "email": "admin-invalid@example.com",
        "password": "wrong-password",
    })
    assert response.status_code == 401


def test_admin_registration_rejects_short_password(client, db):
    headers = _create_admin_and_login(client, db)
    response = client.post("/admin/register", headers=headers, json={
        "name": "Weak Password Admin",
        "email": "weak-admin@example.com",
        "password": "short-pass",
        "correct_password": "short-pass",
    })
    assert response.status_code == 422
    assert db.query(Admin).filter(Admin.email == "weak-admin@example.com").first() is None


def test_admin_email_unique_index_is_case_insensitive(db):
    # Alembic owns this functional index; create_all() intentionally does not.
    # Install the same constraint in the isolated SQLite test database.
    db.execute(text(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_admin_email_lower "
        "ON admin (lower(email))"
    ))
    db.commit()

    db.add(Admin(
        name="First Admin",
        email="Case.Unique@Example.COM",
        password=hash_password("first-admin-password"),
    ))
    db.commit()

    db.add(Admin(
        name="Second Admin",
        email="case.unique@example.com",
        password=hash_password("second-admin-password"),
    ))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()

    assert db.query(Admin).filter(
        func.lower(Admin.email) == "case.unique@example.com"
    ).count() == 1

