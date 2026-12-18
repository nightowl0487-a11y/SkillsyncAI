from datetime import datetime, timezone

from models.basemodel import Project as ProjectModel, Student as StudentModel


def create_project_student(client, token_headers):
    student_data = {
        "name": "Test User",
        "dept": "CS",
        "email": "testuser@example.com",
        "year": 3,
        "cgpa": 9.0,
        "domain": "AI",
    }
    response = client.post(
        "/students/add-student",
        json=student_data,
        headers=token_headers,
    )
    assert response.status_code == 201
    return response.json()


def create_project(client, token_headers, title="Portfolio API", description="A FastAPI project"):
    return client.post(
        "/projects/add-project",
        json={"title": title, "description": description},
        headers=token_headers,
    )


def test_create_and_list_my_projects(client, token_headers):
    student = create_project_student(client, token_headers)

    created = create_project(client, token_headers)
    assert created.status_code == 201
    project = created.json()
    assert project["title"] == "Portfolio API"
    assert project["description"] == "A FastAPI project"
    assert project["sid"] == student["sid"]

    listed = client.get("/projects/my-projects", headers=token_headers)
    assert listed.status_code == 200
    assert [item["pid"] for item in listed.json()] == [project["pid"]]

    by_student = client.get(
        f"/projects/student/{student['sid']}",
        headers=token_headers,
    )
    assert by_student.status_code == 200
    assert [item["pid"] for item in by_student.json()] == [project["pid"]]


def test_add_project_requires_student_profile(client, token_headers):
    response = create_project(
        client,
        token_headers,
        title="Orphan project",
        description="Should not be created",
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Student profile not found"


def test_update_my_project_supports_partial_updates(client, token_headers):
    create_project_student(client, token_headers)
    created = create_project(client, token_headers)
    project_id = created.json()["pid"]

    updated = client.put(
        f"/projects/update-project/{project_id}",
        json={"title": "Updated portfolio"},
        headers=token_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Updated portfolio"
    assert updated.json()["description"] == "A FastAPI project"


def test_update_project_rejects_empty_or_null_payload(client, token_headers):
    create_project_student(client, token_headers)
    created = create_project(client, token_headers)
    project_id = created.json()["pid"]

    empty = client.put(
        f"/projects/update-project/{project_id}",
        json={},
        headers=token_headers,
    )
    assert empty.status_code == 422

    null_value = client.put(
        f"/projects/update-project/{project_id}",
        json={"title": None},
        headers=token_headers,
    )
    assert null_value.status_code == 422


def test_project_endpoints_cannot_access_another_students_data(
    client, token_headers, db
):
    create_project_student(client, token_headers)

    other_student = StudentModel(
        name="Other Student",
        dept="CS",
        email="other@example.com",
        year=2,
        cgpa=8.0,
        domain="Data",
        created_at=datetime.now(timezone.utc),
    )
    db.add(other_student)
    db.commit()
    db.refresh(other_student)

    other_project = ProjectModel(
        sid=other_student.sid,
        title="Private project",
        description="Belongs to another student",
    )
    db.add(other_project)
    db.commit()
    db.refresh(other_project)

    list_response = client.get(
        f"/projects/student/{other_student.sid}",
        headers=token_headers,
    )
    update_response = client.put(
        f"/projects/update-project/{other_project.pid}",
        json={"title": "Attempted takeover"},
        headers=token_headers,
    )
    delete_response = client.delete(
        f"/projects/delete-project/{other_project.pid}",
        headers=token_headers,
    )

    assert list_response.status_code == 404
    assert update_response.status_code == 404
    assert delete_response.status_code == 404

    # Verify persisted state through a fresh query. The API dependency and
    # fixture can expire/detach ORM instances across request transactions.
    persisted_project = (
        db.query(ProjectModel)
        .filter(ProjectModel.pid == other_project.pid)
        .first()
    )
    assert persisted_project is not None
    assert persisted_project.title == "Private project"


def test_delete_my_project(client, token_headers):
    create_project_student(client, token_headers)
    created = create_project(
        client,
        token_headers,
        title="Delete me",
        description="Temporary project",
    )
    assert created.status_code == 201
    project_id = created.json()["pid"]

    deleted = client.delete(
        f"/projects/delete-project/{project_id}",
        headers=token_headers,
    )
    assert deleted.status_code == 200
    assert deleted.json() == {"message": "Project deleted successfully"}

    listed = client.get("/projects/my-projects", headers=token_headers)
    assert listed.status_code == 200
    assert all(item["pid"] != project_id for item in listed.json())
