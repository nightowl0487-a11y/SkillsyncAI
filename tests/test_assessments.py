from auth.auth import hash_password
from models.basemodel import Admin


def _admin_headers(client, db):
    db.add(
        Admin(
            name="Assessment Admin",
            email="assessment-admin@example.com",
            password=hash_password("assessment-admin-password"),
        )
    )
    db.commit()
    response = client.post(
        "/admin/login",
        json={
            "email": "assessment-admin@example.com",
            "password": "assessment-admin-password",
        },
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _assessment_payload():
    return {
        "title": "API Fundamentals",
        "description": "Basic API concepts",
        "question": [
            {
                "question_text": "Which HTTP method retrieves a resource?",
                "question_options": ["POST", "GET", "DELETE"],
                "correct_option_index": 1,
            }
        ],
    }


def test_assessment_creation_requires_admin(client):
    response = client.post("/assesment/assesments/", json=_assessment_payload())
    assert response.status_code == 401


def test_admin_can_publish_and_authenticated_student_can_read_assessment(
    client, token_headers, db
):
    admin_headers = _admin_headers(client, db)
    created = client.post(
        "/assesment/assesments/",
        json=_assessment_payload(),
        headers=admin_headers,
    )
    assert created.status_code == 201

    listed = client.get("/assesment/assesments/", headers=token_headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assessment_id = listed.json()[0]["assesment_id"]
    assert listed.json()[0]["title"] == "API Fundamentals"

    detail = client.get(
        f"/assesment/assesments/{assessment_id}",
        headers=token_headers,
    )
    assert detail.status_code == 200
    question = detail.json()["questions"][0]
    assert question["options"] == ["POST", "GET", "DELETE"]
    assert "correct_option_index" not in question


def test_assessment_submission_is_graded_and_checks_answer_count(
    client, token_headers, db
):
    admin_headers = _admin_headers(client, db)
    created = client.post(
        "/assesment/assesments/",
        json=_assessment_payload(),
        headers=admin_headers,
    )
    assert created.status_code == 201
    assessment_id = client.get(
        "/assesment/assesments/",
        headers=token_headers,
    ).json()[0]["assesment_id"]

    result = client.post(
        "/assesment/assesments/submit",
        json={"assesment_id": assessment_id, "select_answers": [1]},
        headers=token_headers,
    )
    assert result.status_code == 200
    assert result.json()["score"] == 1
    assert result.json()["total"] == 1
    assert result.json()["percentage"] == 100.0

    invalid = client.post(
        "/assesment/assesments/submit",
        json={"assesment_id": assessment_id, "select_answers": []},
        headers=token_headers,
    )
    assert invalid.status_code == 400

    invalid_option = client.post(
        "/assesment/assesments/submit",
        json={"assesment_id": assessment_id, "select_answers": [99]},
        headers=token_headers,
    )
    assert invalid_option.status_code == 400


def test_student_cannot_publish_assessment(client, token_headers):
    response = client.post(
        "/assesment/assesments/",
        json=_assessment_payload(),
        headers=token_headers,
    )
    assert response.status_code == 403


def test_assessment_rejects_invalid_question_configuration(client, db):
    admin_headers = _admin_headers(client, db)
    empty = _assessment_payload()
    empty["question"] = []
    response = client.post(
        "/assesment/assesments/",
        json=empty,
        headers=admin_headers,
    )
    assert response.status_code == 400

    invalid_index = _assessment_payload()
    invalid_index["question"][0]["correct_option_index"] = 3
    response = client.post(
        "/assesment/assesments/",
        json=invalid_index,
        headers=admin_headers,
    )
    assert response.status_code == 400
