from unittest.mock import Mock, patch
from datetime import datetime, timezone

from models.basemodel import Resume, Student


def create_student(db, sid=301):
    student = Student(
        sid=sid,
        name="Resume User",
        dept="CS",
        email="testuser@example.com",
        year=3,
        cgpa=9.0,
        domain="AI",
        created_at=datetime.now(timezone.utc),
    )
    db.add(student)
    db.commit()
    return student


def test_upload_resume_returns_saved_resume(client, token_headers, db):
    create_student(db)

    response = client.post(
        "/resume/upload-resume",
        files={"file": ("resume.pdf", b"%PDF-1.4\\nvalid test fixture", "application/pdf")},
        headers=token_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["sid"] == 301
    assert body["file_name"] == "resume.pdf"
    assert body["public_id"].startswith("resume-")


def test_update_resume_returns_updated_fields(client, token_headers, db):
    student = create_student(db, sid=302)
    resume = Resume(
        sid=student.sid,
        public_id="resume-existing",
        file_name="old.pdf",
        file_data=b"old bytes",
    )
    db.add(resume)
    db.commit()

    response = client.put(
        "/resume/update-resume",
        params={"student_id": student.sid},
        json={"file_name": "updated.pdf"},
        headers=token_headers,
    )

    assert response.status_code == 200
    assert response.json()["file_name"] == "updated.pdf"


def test_delete_resume_removes_logged_in_students_resume(client, token_headers, db):
    student = create_student(db, sid=306)
    resume = Resume(
        sid=student.sid,
        public_id="resume-delete",
        file_name="delete.pdf",
        file_data=b"pdf bytes",
    )
    db.add(resume)
    db.commit()

    response = client.delete(
        "/resume/delete-resume",
        headers=token_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"message": "Resume deleted successfully"}
    assert db.query(Resume).filter(Resume.r_id == resume.r_id).first() is None


def test_delete_resume_returns_not_found_when_missing(client, token_headers, db):
    create_student(db, sid=307)

    response = client.delete(
        "/resume/delete-resume",
        headers=token_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Resume not found"


def test_gist_model_returns_ai_response(client, token_headers, db):
    student = create_student(db, sid=303)
    resume = Resume(
        sid=student.sid,
        public_id="resume-ai",
        file_name="ai.pdf",
        file_data=b"pdf bytes",
    )
    db.add(resume)
    db.commit()

    document = Mock(page_content="Python and FastAPI")
    model = Mock()
    model.invoke.return_value.content = "Use more measurable resume bullets."

    with patch("routes.resume.embedding_documents", return_value=Mock(invoke=Mock(return_value=[document]))), \
         patch("routes.resume.model_initalization", return_value=model):
        response = client.post(
            "/resume/gist-model",
            params={"resumeid": resume.r_id},
            json={"msg": "How can I improve this resume?"},
            headers=token_headers,
        )

    assert response.status_code == 200
    assert response.json() == "Use more measurable resume bullets."
    model.invoke.assert_called_once()


def test_gist_model_cleans_structured_ai_response(client, token_headers, db):
    student = create_student(db, sid=305)
    resume = Resume(
        sid=student.sid,
        public_id="resume-clean",
        file_name="clean.pdf",
        file_data=b"pdf bytes",
    )
    db.add(resume)
    db.commit()

    document = Mock(page_content="Python and FastAPI")
    model = Mock()
    model.invoke.return_value.content = [
        {"text": "## Resume feedback\n"},
        {"text": "- Add measurable results.\n"},
        {"text": "- Remove outdated skills."},
    ]

    with patch("routes.resume.embedding_documents", return_value=Mock(invoke=Mock(return_value=[document]))), \
         patch("routes.resume.model_initalization", return_value=model):
        response = client.post(
            "/resume/gist-model",
            params={"resumeid": resume.r_id},
            json={"msg": "Give me clean feedback."},
            headers=token_headers,
        )

    assert response.status_code == 200
    assert response.json() == (
        "## Resume feedback\n"
        "- Add measurable results.\n"
        "- Remove outdated skills."
    )


def test_gist_model_rejects_empty_input(client, token_headers, db):
    student = create_student(db, sid=304)
    resume = Resume(
        sid=student.sid,
        public_id="resume-empty",
        file_name="empty.pdf",
        file_data=b"pdf bytes",
    )
    db.add(resume)
    db.commit()

    response = client.post(
        "/resume/gist-model",
        params={"resumeid": resume.r_id},
        json={"msg": "   "},
        headers=token_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "The payload is empty"

def test_student_cannot_update_another_students_resume(client, token_headers, db):
    create_student(db, sid=308)
    owner = Student(
        name="Other Student",
        dept="CS",
        email="other-resume@example.com",
        year=2,
        cgpa=8.0,
        domain="Engineering",
    )
    db.add(owner)
    db.commit()
    db.refresh(owner)
    db.add(Resume(
        sid=owner.sid,
        public_id="resume-private",
        file_name="private.pdf",
        file_data=b"%PDF-1.4 private",
    ))
    db.commit()

    response = client.put(
        "/resume/update-resume",
        params={"student_id": owner.sid},
        json={"file_name": "changed.pdf"},
        headers=token_headers,
    )
    assert response.status_code == 403


def test_upload_resume_rejects_invalid_pdf_signature(client, token_headers, db):
    create_student(db, sid=309)
    response = client.post(
        "/resume/upload-resume",
        files={"file": ("fake.pdf", b"not a PDF", "application/pdf")},
        headers=token_headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Uploaded file is not a valid PDF"


def test_upload_resume_rejects_files_over_size_limit(client, token_headers, db):
    create_student(db, sid=310)
    oversized_pdf = b"%PDF-1.4\n" + (b"x" * (10 * 1024 * 1024))
    response = client.post(
        "/resume/upload-resume",
        files={"file": ("large.pdf", oversized_pdf, "application/pdf")},
        headers=token_headers,
    )
    assert response.status_code == 413
    assert response.json()["detail"] == "Resume file must be 10 MB or smaller"


def test_update_resume_rejects_files_over_size_limit(client, token_headers, db):
    student = create_student(db, sid=311)
    db.add(Resume(
        sid=student.sid,
        public_id="resume-update-limit",
        file_name="existing.pdf",
        file_data=b"%PDF-1.4 existing",
    ))
    db.commit()

    oversized_pdf = "%PDF-1.4" + ("x" * (10 * 1024 * 1024))
    response = client.put(
        "/resume/update-resume",
        params={"student_id": student.sid},
        json={"file_data": oversized_pdf},
        headers=token_headers,
    )
    assert response.status_code == 413
    assert response.json()["detail"] == "Resume file must be 10 MB or smaller"

def test_gist_model_rejects_prompt_over_limit_before_ai_call(client, token_headers, db):
    create_student(db, sid=312)
    response = client.post(
        "/resume/gist-model",
        json={"msg": "x" * 4001},
        headers=token_headers,
    )

    assert response.status_code == 422


def test_gist_model_returns_bad_request_for_malformed_pdf(client, token_headers, db):
    student = create_student(db, sid=313)
    resume = Resume(
        sid=student.sid,
        public_id="resume-malformed",
        file_name="malformed.pdf",
        file_data=b"%PDF-1.4 this is not a structurally valid PDF",
    )
    db.add(resume)
    db.commit()

    with patch(
        "routes.resume.embedding_documents",
        side_effect=ValueError("The uploaded PDF could not be parsed"),
    ) as parse_pdf:
        response = client.post(
            "/resume/gist-model",
            params={"resumeid": resume.r_id},
            json={"msg": "Summarize this resume"},
            headers=token_headers,
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "The uploaded PDF could not be parsed"
    parse_pdf.assert_called_once_with(resume.file_data)

def test_student_cannot_delete_another_students_resume(client, token_headers, db):
    create_student(db, sid=314)
    other = Student(
        name="Other Resume Owner",
        dept="CS",
        email="other-delete-resume@example.com",
        year=2,
        cgpa=8.0,
        domain="Engineering",
    )
    db.add(other)
    db.commit()
    db.refresh(other)
    private_resume = Resume(
        sid=other.sid,
        public_id="resume-other-private",
        file_name="private.pdf",
        file_data=b"%PDF-1.4 private",
    )
    db.add(private_resume)
    db.commit()
    db.refresh(private_resume)

    response = client.delete("/resume/delete-resume", headers=token_headers)

    assert response.status_code == 404
    assert (
        db.query(Resume)
        .filter(Resume.r_id == private_resume.r_id)
        .first()
        is not None
    )

