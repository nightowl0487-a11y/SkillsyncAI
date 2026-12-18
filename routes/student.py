from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database.database import get_db
from models.basemodel import Student as StudentModel
from schemas.pydantic_models import StudentCreate, StudentUpdate, StudentResponse
from auth.auth import get_current_user

router = APIRouter()


def _get_owned_student(student_id: int, current_user: dict, db: Session):
    student = db.query(StudentModel).filter(
        StudentModel.sid == student_id,
        StudentModel.email == current_user.get("sub"),
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    return student


@router.get("/get-student-details", response_model=StudentResponse)
def student_details(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    return _get_owned_student(student_id, current_user, db)


@router.get("/students-me", response_model=StudentResponse, status_code=200)
def get_my_profile(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    student = db.query(StudentModel).filter(StudentModel.email == current_user.get("sub")).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found. Please add your profile first.")
    return student


@router.post("/add-student-details", response_model=StudentResponse, status_code=201)
@router.post("/add-student", response_model=StudentResponse, status_code=201, include_in_schema=False)
def add_student(
    student: StudentCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    email = current_user.get("sub")
    if not email:
        raise HTTPException(status_code=401, detail="Invalid authenticated user")

    existing = db.query(StudentModel).filter(StudentModel.email == email).first()
    if existing:
        raise HTTPException(status_code=409, detail="A student with this email already exists")

    data = student.model_dump(exclude={"sid", "email"})
    db_student = StudentModel(
        **data,
        email=email,
        created_at=datetime.now(timezone.utc),
    )
    db.add(db_student)
    db.commit()
    db.refresh(db_student)
    return db_student


@router.put("/update-student", response_model=StudentResponse)
def update_student(
    student_id: int,
    payload: StudentUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    student = _get_owned_student(student_id, current_user, db)
    update_data = payload.model_dump(exclude_unset=True, exclude={"email"})
    for key, value in update_data.items():
        setattr(student, key, value)

    db.commit()
    db.refresh(student)
    return student


@router.delete("/delete-student/{student_id}", status_code=200)
def delete_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    student = _get_owned_student(student_id, current_user, db)
    db.delete(student)
    db.commit()
    return {"message": "Student deleted successfully"}


@router.get("/all-students", response_model=list[StudentResponse])
def get_all_students(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return db.query(StudentModel).all()
