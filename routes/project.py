from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database.database import get_db
from auth.auth import get_current_user
from models.basemodel import Student as StudentModel, Project as ProjectModel
from schemas.pydantic_models import ProjectCreate, ProjectUpdate, ProjectResponse

router = APIRouter()


def get_student_by_user(current_user: dict, db: Session) -> StudentModel:
    """Return the student profile belonging to the authenticated user."""
    email = current_user.get("sub")
    if not email:
        raise HTTPException(status_code=401, detail="Invalid authenticated user")

    student = db.query(StudentModel).filter(StudentModel.email == email).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")
    return student


@router.post("/add-project", response_model=ProjectResponse, status_code=201)
def add_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Create a project for the authenticated student's profile."""
    student = get_student_by_user(current_user, db)
    project = ProjectModel(
        sid=student.sid,
        title=payload.title,
        description=payload.description,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("/my-projects", response_model=list[ProjectResponse])
def get_my_projects(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """List only projects owned by the authenticated student."""
    student = get_student_by_user(current_user, db)
    return (
        db.query(ProjectModel)
        .filter(ProjectModel.sid == student.sid)
        .all()
    )


@router.get("/student/{student_id}", response_model=list[ProjectResponse])
def get_projects_by_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """List a student's projects; cross-student reads require an administrator."""
    if current_user.get("role") == "admin":
        student = (
            db.query(StudentModel)
            .filter(StudentModel.sid == student_id)
            .first()
        )
    else:
        student = (
            db.query(StudentModel)
            .filter(
                StudentModel.sid == student_id,
                StudentModel.email == current_user.get("sub"),
            )
            .first()
        )

    # Use the same response for missing and non-owned profiles to avoid
    # disclosing whether another student's identifier exists.
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    return (
        db.query(ProjectModel)
        .filter(ProjectModel.sid == student.sid)
        .all()
    )


@router.put("/update-project/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Update a project only when it belongs to the authenticated student."""
    student = get_student_by_user(current_user, db)
    project = (
        db.query(ProjectModel)
        .filter(
            ProjectModel.pid == project_id,
            ProjectModel.sid == student.sid,
        )
        .first()
    )
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    update_data = payload.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(
            status_code=422,
            detail="At least one project field must be provided",
        )
    if any(value is None for value in update_data.values()):
        raise HTTPException(
            status_code=422,
            detail="Project fields cannot be null",
        )

    for key, value in update_data.items():
        setattr(project, key, value)

    db.commit()
    db.refresh(project)
    return project


@router.delete("/delete-project/{project_id}", status_code=200)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Delete a project only when it belongs to the authenticated student."""
    student = get_student_by_user(current_user, db)
    project = (
        db.query(ProjectModel)
        .filter(
            ProjectModel.pid == project_id,
            ProjectModel.sid == student.sid,
        )
        .first()
    )
    if not project:
        raise HTTPException(
            status_code=404,
            detail="Project not found or not yours to delete",
        )

    db.delete(project)
    db.commit()
    return {"message": "Project deleted successfully"}
