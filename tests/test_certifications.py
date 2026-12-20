from models.basemodel import Student, certification


def _create_student(db, email, name):
    student = Student(
        name=name,
        dept="CS",
        email=email,
        year=3,
        cgpa=8.0,
        domain="Engineering",
    )
    db.add(student)
    db.commit()
    db.refresh(student)
    return student


def test_student_can_view_own_certifications(client, token_headers, db):
    student = _create_student(db, "testuser@example.com", "Current Student")
    cert = certification(sid=student.sid, title="Python")
    db.add(cert)
    db.commit()

    response = client.get("/certifications/my-certifications", headers=token_headers)
    assert response.status_code == 200
    assert [item["title"] for item in response.json()] == ["Python"]


def test_student_cannot_view_another_students_certifications(client, token_headers, db):
    _create_student(db, "testuser@example.com", "Current Student")
    other = _create_student(db, "other@example.com", "Other Student")
    db.add(certification(sid=other.sid, title="Private Certificate"))
    db.commit()

    response = client.get(
        f"/certifications/student/{other.sid}",
        headers=token_headers,
    )
    assert response.status_code == 404

def test_student_cannot_delete_another_students_certification(client, token_headers, db):
    _create_student(db, "testuser@example.com", "Current Student")
    other = _create_student(db, "other-delete-cert@example.com", "Other Student")
    private_cert = certification(sid=other.sid, title="Private Certificate")
    db.add(private_cert)
    db.commit()
    db.refresh(private_cert)

    response = client.delete(
        f"/certifications/delete-certification/{private_cert.cert_id}",
        headers=token_headers,
    )

    assert response.status_code == 404
    assert (
        db.query(certification)
        .filter(certification.cert_id == private_cert.cert_id)
        .first()
        is not None
    )

