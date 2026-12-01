def login(client):
    return client.post("/api/auth/login", json={"username": "admin", "password": "TestPassword123"})


def test_health(client):
    assert client.get("/api/health").status_code == 200


def test_login_and_me(client):
    response = login(client)
    assert response.status_code == 200
    assert client.get("/api/auth/me").json["user"]["username"] == "admin"


def test_student_registration(client):
    login(client)
    response = client.post("/api/students", json={"student_id": "STU-001", "full_name": "Asha Sharma"})
    assert response.status_code == 201
    assert response.json["student"]["student_id"] == "STU-001"


def test_duplicate_student_id_rejected(client):
    login(client)
    payload = {"student_id": "STU-001", "full_name": "Asha Sharma"}
    assert client.post("/api/students", json=payload).status_code == 201
    assert client.post("/api/students", json=payload).status_code == 409
