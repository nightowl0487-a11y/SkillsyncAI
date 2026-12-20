from models.basemodel import Skills, Student


def _create_student(db, email, name):
    student = Student(
        name=name,
        dept="CS",
        email=email,
        year=2,
        cgpa=8.0,
        domain="Engineering",
    )
    db.add(student)
    db.commit()
    db.refresh(student)
    return student


def test_student_can_view_own_skills(client, token_headers, db):
    student = _create_student(db, "testuser@example.com", "Current Student")
    db.add(Skills(sid=student.sid, title="Python"))
    db.commit()

    response = client.get(f"/skills/student/{student.sid}", headers=token_headers)
    assert response.status_code == 200
    assert [item["title"] for item in response.json()] == ["Python"]


def test_student_cannot_view_another_students_skills(client, token_headers, db):
    _create_student(db, "testuser@example.com", "Current Student")
    other = _create_student(db, "other-skills@example.com", "Other Student")
    db.add(Skills(sid=other.sid, title="Private Skill"))
    db.commit()

    response = client.get(f"/skills/student/{other.sid}", headers=token_headers)
    assert response.status_code == 404


def test_add_skill_requires_existing_student_profile(client, token_headers):
    response = client.post(
        "/skills/add-skill",
        json={"title": "Python"},
        headers=token_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Student profile not found"

def test_student_cannot_delete_another_students_skill(client, token_headers, db):
    _create_student(db, "testuser@example.com", "Current Student")
    other = _create_student(db, "other-delete-skill@example.com", "Other Student")
    private_skill = Skills(sid=other.sid, title="Private Skill")
    db.add(private_skill)
    db.commit()
    db.refresh(private_skill)

    response = client.delete(
        f"/skills/delete-skill/{private_skill.skill_id}",
        headers=token_headers,
    )

    assert response.status_code == 404
    assert db.query(Skills).filter(Skills.skill_id == private_skill.skill_id).first() is not None

