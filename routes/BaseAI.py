import re

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from langchain_core.messages import HumanMessage, SystemMessage

from auth.auth import get_current_user
from database.database import get_db
from schemas.pydantic_models import Resumegist
from models.basemodel import Resume, Student
from ai.ai import model_initalization, system_prompt
from ai.main_docloader import embedding_documents

router = APIRouter()


def _clean_ai_content(content) -> str:
    if isinstance(content, str):
        text = content
    elif isinstance(content, dict):
        return _clean_ai_content(content.get("text", content.get("content", "")))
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


@router.post("/ai-chat", status_code=200)
def resume_gist(
    payload: Resumegist,
    resumeid: int | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if not payload.msg.strip():
        raise HTTPException(status_code=400, detail="The message is empty")

    student = db.query(Student).filter(Student.email == current_user.get("sub")).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")

    resume_query = db.query(Resume).filter(Resume.sid == student.sid)
    if resumeid is not None:
        resume_query = resume_query.filter(Resume.r_id == resumeid)
    resume = resume_query.first()
    if not resume or not resume.file_data:
        raise HTTPException(status_code=404, detail="Resume not found")

    retriever = embedding_documents(resume.file_data)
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
