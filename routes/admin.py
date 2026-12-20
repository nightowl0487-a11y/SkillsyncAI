import hmac

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from auth.auth import create_access_token, get_current_user, hash_password, verify_password
from database.database import get_db
from models.basemodel import Admin
from schemas.pydantic_models import AdminCreate, AdminLogin

router = APIRouter()


@router.post("/register", status_code=201)
def register_admin(
    payload: AdminCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    if payload.password != payload.correct_password:
        raise HTTPException(status_code=400, detail="Passwords do not match")

    # Case-insensitive lookup also protects accounts created before
    # request-level email normalization was introduced.
    existing = db.query(Admin).filter(func.lower(Admin.email) == payload.email).first()
    if existing:
        raise HTTPException(status_code=409, detail="Admin email already registered")

    admin = Admin(
        name=payload.name,
        email=payload.email,
        password=hash_password(payload.password),
    )
    db.add(admin)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        # The functional unique index closes the race between the pre-check
        # above and the insert when two registrations arrive concurrently.
        raise HTTPException(status_code=409, detail="Admin email already registered") from exc
    db.refresh(admin)

    token = create_access_token({"sub": admin.email, "role": "admin"})
    return {"access_token": token, "token_type": "bearer"}


@router.post("/login")
def login_admin(payload: AdminLogin, db: Session = Depends(get_db)):
    # Match legacy rows whose stored email was not normalized.
    admin = db.query(Admin).filter(func.lower(Admin.email) == payload.email).first()
    if not admin:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not verify_password(payload.password, admin.password):
        # Before password hashing was introduced, administrator passwords
        # were stored as plaintext. Migrate a matching legacy record on login.
        if not isinstance(admin.password, str) or not hmac.compare_digest(payload.password, admin.password):
            raise HTTPException(status_code=401, detail="Invalid email or password")

        admin.password = hash_password(payload.password)
        db.commit()

    token = create_access_token({"sub": admin.email, "role": "admin"})
    return {"access_token": token, "token_type": "bearer"}
