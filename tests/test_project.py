def create_project_student(client, token_headers, sid=201):
    student_data = {
        "sid": sid,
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
    assert response.status_code in (200, 201)
    return student_data


def test_create_and_list_my_projects(client, token_headers):
    create_project_student(client, token_headers)

    created = client.post(
        "/projects/add-project",
        json={"title": "Portfolio API", "description": "A FastAPI project"},
        headers=token_headers,
    )
    assert created.status_code == 201
    project = created.json()
    assert project["title"] == "Portfolio API"
    assert project["description"] == "A FastAPI project"
    assert project["sid"] == 201

    listed = client.get("/projects/my-projects", headers=token_headers)
    assert listed.status_code == 200
    assert any(item["pid"] == project["pid"] for item in listed.json())


def test_add_project_requires_student_profile(client, token_headers):
    response = client.post(
        "/projects/add-project",
        json={"title": "Orphan project", "description": "Should not be created"},
        headers=token_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Student is not found"


def test_delete_my_project(client, token_headers):
    create_project_student(client, token_headers, sid=202)

    created = client.post(
        "/projects/add-project",
        json={"title": "Delete me", "description": "Temporary project"},
        headers=token_headers,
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
