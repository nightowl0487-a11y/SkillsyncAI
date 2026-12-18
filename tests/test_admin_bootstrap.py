import pytest

from auth.auth import verify_password
from models.basemodel import Admin
from scripts.create_admin import create_initial_admin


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
