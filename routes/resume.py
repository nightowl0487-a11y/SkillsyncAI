from uuid import uuid4
import re

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy.orm import Session

from ai.ai import model_initalization, system_prompt
from ai.main_docloader import embedding_documents
from database.database import get_db
from auth.auth import get_current_user
from models.basemodel import Resume, Student
from schemas.pydantic_models import ResumeResponse, ResumeUpdate, Resumegist, ResumeName

router = APIRouter()

# Bound memory and database usage for user-provided PDF uploads.
MAX_RESUME_SIZE_BYTES = 10 * 1024 * 1024


def _clean_ai_content(content) -> str:
    if isinstance(content, str):
        text = content
    elif isinstance(content, dict):
        text = content.get("text", content.get("content", ""))
        return _clean_ai_content(text)
    elif isinstance(content, list):
        text = "\n".join(
            _clean_ai_content(item) for item in content
            if isinstance(item, (str, dict, list))
        )
    else:
        text = str(content)

    text = re.sub(r"```(?:markdown|md)?\s*", "", text, flags=re.IGNORECASE)
    text = text.replace("```", "")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    return "\n".join(lines).strip()


def _get_current_student(current_user: dict, db: Session) -> Student:
    student = db.query(Student).filter(
        Student.email == current_user.get("sub")
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")
    return student


@router.post("/gist-model", status_code=200)
async def resume_gist(
    payload: Resumegist,
    resumeid: int | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if not payload.msg.strip():
        raise HTTPException(status_code=400, detail="The payload is empty")

    student = _get_current_student(current_user, db)
    resume_query = db.query(Resume).filter(Resume.sid == student.sid)
    if resumeid is not None:
        resume_query = resume_query.filter(Resume.r_id == resumeid)

    resume = resume_query.first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume is not found")
    if not resume.file_data:
        raise HTTPException(status_code=404, detail="file_data is not found")

    try:
        retriever = embedding_documents(resume.file_data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Resume processing is unavailable") from exc
    if retriever is None:
        raise HTTPException(status_code=503, detail="Resume retriever is unavailable")

    llm = model_initalization()
    if llm is None:
        raise HTTPException(status_code=503, detail="AI model is unavailable")

    documents = retriever.invoke(payload.msg)
    context = "\n\n".join(document.page_content for document in documents)
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"Resume context:\n{context}\n\nQuestion: {payload.msg}"),
    ]
    response = llm.invoke(messages)
    return _clean_ai_content(response.content)


@router.post("/upload-resume", response_model=ResumeResponse, status_code=201)
async def add_resume(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    student = _get_current_student(current_user, db)
    existing = db.query(Resume).filter(Resume.sid == student.sid).first()
    if existing:
        raise HTTPException(status_code=409, detail="Resume already exists for the student")

    file_data = await file.read(MAX_RESUME_SIZE_BYTES + 1)
    if len(file_data) > MAX_RESUME_SIZE_BYTES:
        raise HTTPException(status_code=413, detail="Resume file must be 10 MB or smaller")
    if not file_data.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid PDF")

    res = Resume(
        sid=student.sid,
        public_id=f"resume-{uuid4().hex}",
        file_name=file.filename or "resume.pdf",
        file_data=file_data,
    )
    db.add(res)
    db.commit()
    db.refresh(res)
    return res


@router.put("/update-resume", response_model=ResumeResponse, status_code=200)
def update_resume(
    student_id: int,
    payload: ResumeUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    student = _get_current_student(current_user, db)
    if student_id != student.sid:
        raise HTTPException(status_code=403, detail="Not allowed to modify another student's resume")

    resume = db.query(Resume).filter(Resume.sid == student.sid).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")

    update_data = payload.model_dump(exclude_unset=True)
    if "file_data" in update_data and update_data["file_data"] is not None:
        if len(update_data["file_data"]) > MAX_RESUME_SIZE_BYTES:
            raise HTTPException(status_code=413, detail="Resume file must be 10 MB or smaller")
        if not update_data["file_data"].startswith(b"%PDF-"):
            raise HTTPException(status_code=400, detail="Uploaded resume data is not a valid PDF")
    for key, value in update_data.items():
        setattr(resume, key, value)

    db.commit()
    db.refresh(resume)
    return resume


@router.get("/get-resume", response_model=ResumeName, status_code=200)
def get_resume(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    student = _get_current_student(current_user, db)
    student_resume = db.query(Resume).filter(Resume.sid == student.sid).first()
    if not student_resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    return ResumeName(file_name=student_resume.file_name)


@router.delete("/delete-resume", status_code=200)
def delete_resume(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    student = _get_current_student(current_user, db)
    resume = db.query(Resume).filter(Resume.sid == student.sid).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")

    db.delete(resume)
    db.commit()
    return {"message": "Resume deleted successfully"}
