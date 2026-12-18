from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from auth.auth import get_current_user
from database.database import get_db
from models.basemodel import Assesment, Question
from schemas.pydantic_models import Assesment_create, Assesment_Submisson

router = APIRouter()


@router.post("/assesments/", response_model=Assesment_create, status_code=201)
def create_assessment(
    data: Assesment_create,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Create an assessment. Only an authenticated administrator may publish one."""
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    if not data.question:
        raise HTTPException(status_code=400, detail="An assessment must contain at least one question")
    for index, item in enumerate(data.question):
        if not item.question_options:
            raise HTTPException(
                status_code=400,
                detail=f"Question {index + 1} must contain at least one option",
            )
        if not 0 <= item.correct_option_index < len(item.question_options):
            raise HTTPException(
                status_code=400,
                detail=f"Question {index + 1} has an invalid correct option index",
            )

    assessment = Assesment(title=data.title, description=data.description)
    db.add(assessment)
    db.flush()

    for item in data.question:
        db.add(
            Question(
                assesment_id=assessment.assesment_id,
                question_text=item.question_text,
                options=item.question_options,
                correct_option_index=item.correct_option_index,
            )
        )

    db.commit()
    return data


@router.get("/assesments/")
def list_assessments(
    db: Session = Depends(get_db),
    _current_user: dict = Depends(get_current_user),
):
    """List available assessments without exposing answer keys or result claims."""
    assessments = (
        db.query(Assesment)
        .order_by(Assesment.assesment_id.desc())
        .all()
    )
    return [
        {
            "assesment_id": item.assesment_id,
            "title": item.title,
            "description": item.description,
        }
        for item in assessments
    ]


@router.get("/assesments/{assesment_id}")
def get_assessment(
    assesment_id: int,
    db: Session = Depends(get_db),
    _current_user: dict = Depends(get_current_user),
):
    """Get assessment questions and options, but never return correct answers."""
    assessment = db.query(Assesment).filter(
        Assesment.assesment_id == assesment_id
    ).first()
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    questions = (
        db.query(Question)
        .filter(Question.assesment_id == assesment_id)
        .order_by(Question.question_id)
        .all()
    )
    return {
        "assesment_id": assessment.assesment_id,
        "title": assessment.title,
        "description": assessment.description,
        "questions": [
            {
                "question_id": question.question_id,
                "question_text": question.question_text,
                "options": question.options,
            }
            for question in questions
        ],
    }


@router.post("/assesments/submit", status_code=200)
def submit_assessment(
    submission: Assesment_Submisson,
    db: Session = Depends(get_db),
    _current_user: dict = Depends(get_current_user),
):
    """Grade a submitted answer list against one assessment."""
    assessment = db.query(Assesment).filter(
        Assesment.assesment_id == submission.assesment_id
    ).first()
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    questions = (
        db.query(Question)
        .filter(Question.assesment_id == submission.assesment_id)
        .order_by(Question.question_id)
        .all()
    )
    if not questions:
        raise HTTPException(status_code=400, detail="Assessment has no questions")
    if len(submission.select_answers) != len(questions):
        raise HTTPException(
            status_code=400,
            detail="Answer count must match the number of assessment questions",
        )

    for index, (selected, question) in enumerate(zip(submission.select_answers, questions)):
        if not 0 <= selected < len(question.options):
            raise HTTPException(
                status_code=400,
                detail=f"Answer {index + 1} is not a valid option for its question",
            )

    score = sum(
        selected == question.correct_option_index
        for selected, question in zip(submission.select_answers, questions)
    )
    total = len(questions)
    return {
        "assesment_id": assessment.assesment_id,
        "score": score,
        "total": total,
        "percentage": round((score / total) * 100, 2),
    }
