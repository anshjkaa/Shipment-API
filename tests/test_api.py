import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel, Session, create_engine
from sqlalchemy.pool import StaticPool

from api import app
from database.sessions import get_session


@pytest.fixture
def client():
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    SQLModel.metadata.create_all(test_engine)

    def get_test_session():
        with Session(test_engine) as session:
            yield session

    app.dependency_overrides[get_session] = get_test_session

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    test_engine.dispose()


def test_register_user(client):
    response = client.post(
        "/create-user",
        json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "testpassword123",
        },
    )

    assert response.status_code == 201
    assert response.json()["username"] == "testuser"
    assert "password_hash" not in response.json()


def test_duplicate_registration(client):
    payload = {
        "username": "testuser",
        "email": "test@example.com",
        "password": "testpassword123",
    }

    client.post("/create-user", json=payload)
    response = client.post("/create-user", json=payload)

    assert response.status_code == 400


def test_login_with_valid_credentials(client):
    client.post(
        "/create-user",
        json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "testpassword123",
        },
    )

    response = client.post(
        "/login",
        json={
            "email": "test@example.com",
            "password": "testpassword123",
        },
    )

    assert response.status_code == 200
    assert response.json()["message"] == "Login successful"
    assert response.json()["token"]


def test_login_with_invalid_password(client):
    client.post(
        "/create-user",
        json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "testpassword123",
        },
    )

    response = client.post(
        "/login",
        json={
            "email": "test@example.com",
            "password": "wrongpassword",
        },
    )

    assert response.status_code == 401


def test_create_and_list_shipments(client):
    payload = {
        "weight": 5.5,
        "content": "Laptop",
        "destination": "New Delhi",
        "expected_delivery": "2027-01-15T12:00:00+00:00",
        "status": "placed",
    }

    create_response = client.post("/new-shipment", json=payload)

    assert create_response.status_code == 201
    assert create_response.json()["content"] == "Laptop"

    list_response = client.get("/shipments")

    assert list_response.status_code == 200
    assert len(list_response.json()) == 1


def test_get_shipment_not_found(client):
    response = client.get("/shipments/999")

    assert response.status_code == 404


def test_reject_invalid_shipment_weight(client):
    response = client.post(
        "/new-shipment",
        json={
            "weight": 0,
            "content": "Laptop",
            "destination": "New Delhi",
            "expected_delivery": "2027-01-15T12:00:00+00:00",
            "status": "placed",
        },
    )

    assert response.status_code == 422


def test_delete_shipment(client):
    payload = {
        "weight": 5.5,
        "content": "Laptop",
        "destination": "New Delhi",
        "expected_delivery": "2027-01-15T12:00:00+00:00",
        "status": "placed",
    }

    create_response = client.post("/new-shipment", json=payload)
    shipment_id = create_response.json()["id"]

    delete_response = client.delete(f"/shipments/{shipment_id}")

    assert delete_response.status_code == 200
    assert client.get(f"/shipments/{shipment_id}").status_code == 404
