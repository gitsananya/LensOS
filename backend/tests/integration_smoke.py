from fastapi.testclient import TestClient

from main import app


with TestClient(app) as client:
    assert client.get("/health/ready").status_code == 200
    assert client.get("/asset").status_code == 401
    credentials = {"email": "ci@example.com", "password": "Example1!"}
    signup = client.post("/auth/signup", json={
        **credentials, "first_name": "Test", "last_name": "User",
    })
    assert signup.status_code == 201, signup.text
    login = client.post("/auth/login", json=credentials)
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['token']}"}
    assert client.get("/asset", headers=headers).json() == []
