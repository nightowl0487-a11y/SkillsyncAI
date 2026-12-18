from models.basemodel import Student as StudentModel


def _student_payload(name="Jane Smith"):
    return {
        "name": name,
        "dept": "CS",
        "email": "testuser@example.com",
        "year": 3,
        "cgpa": 8.7,
        "domain": "Software Development",
    }


def test_add_student_success(client, token_headers):
    response = client.post(
        "/students/add-student-details",
        json=_student_payload("John Doe"),
        headers=token_headers,
    )
    assert response.status_code == 201
    assert response.json()["name"] == "John Doe"
    assert response.json()["email"] == "testuser@example.com"
    assert response.json()["sid"] is not None


def test_get_student_details_success(client, token_headers):
    created = client.post(
        "/students/add-student-details",
        json=_student_payload(),
        headers=token_headers,
    )
    student_id = created.json()["sid"]

    response = client.get(
        f"/students/get-student-details?student_id={student_id}",
        headers=token_headers,
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Jane Smith"
    assert response.json()["email"] == "testuser@example.com"
    assert response.json()["sid"] == student_id


def test_get_student_details_not_found(client, token_headers):
    response = client.get(
        "/students/get-student-details?student_id=9999",
        headers=token_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Student not found"


def test_update_student_success(client, token_headers):
    created = client.post(
        "/students/add-student-details",
        json=_student_payload("Bob Miller"),
        headers=token_headers,
    )
    student_id = created.json()["sid"]

    response = client.put(
        f"/students/update-student?student_id={student_id}",
        json={"name": "Bob Miller Jr.", "cgpa": 8.0},
        headers=token_headers,
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Bob Miller Jr."
    assert response.json()["cgpa"] == 8.0


def test_update_student_not_found(client, token_headers):
    response = client.put(
        "/students/update-student?student_id=9999",
        json={"name": "Nonexistent"},
        headers=token_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Student not found"


def test_student_cannot_read_another_students_profile(client, token_headers, db):
    other = StudentModel(
        name="Other Student",
        dept="CS",
        email="other@example.com",
        year=2,
        cgpa=7.5,
        domain="Security",
    )
    db.add(other)
    db.commit()
    db.refresh(other)

    response = client.get(
        f"/students/get-student-details?student_id={other.sid}",
        headers=token_headers,
    )
    assert response.status_code == 404
