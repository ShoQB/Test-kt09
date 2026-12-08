import asyncio
import uuid

import httpx
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app

@pytest.fixture
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test/api") as client:
        yield client


def make_user_payload():
    suffix = uuid.uuid4().hex[:10]
    return {
        "username": f"testuser_{suffix}",
        "password": "testpass123",
        "email": f"testuser_{suffix}@example.com",
        "name": "Test User",
    }


@pytest_asyncio.fixture
async def registered_user(client):
    payload = make_user_payload()
    response = await client.post("/register", json=payload)
    assert response.status_code == 201, response.text
    body = response.json()
    assert "access_token" in body
    return {**payload, "access_token": body["access_token"]}


@pytest_asyncio.fixture
async def auth_headers(registered_user):
    return {"Authorization": f"Bearer {registered_user['access_token']}"}


@pytest.mark.asyncio
async def test_register_success(client):
    payload = make_user_payload()

    response = await client.post("/register", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert "access_token" in body
    assert body.get("username") == payload["username"]
    assert body.get("email") == payload["email"]


@pytest.mark.asyncio
async def test_register_duplicate_user(client, registered_user):
    payload = {
        "username": registered_user["username"],
        "password": registered_user["password"],
        "email": registered_user["email"],
        "name": registered_user["name"],
    }

    response = await client.post("/register", json=payload)

    assert response.status_code in (400, 409)


@pytest.mark.asyncio
async def test_register_missing_username(client):
    payload = {
        "password": "testpass123",
        "email": "missing_username@example.com",
        "name": "Test User",
    }

    response = await client.post("/register", json=payload)

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_register_empty_password(client):
    payload = {
        "username": f"empty_pass_{uuid.uuid4().hex[:8]}",
        "password": "",
        "email": "empty_pass@example.com",
        "name": "Test User",
    }

    response = await client.post("/register", json=payload)

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_register_invalid_email(client):
    payload = {
        "username": f"bad_email_{uuid.uuid4().hex[:8]}",
        "password": "testpass123",
        "email": "not-an-email",
        "name": "Test User",
    }

    response = await client.post("/register", json=payload)

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_login_success(client, registered_user):
    payload = {
        "username": registered_user["username"],
        "password": registered_user["password"],
    }

    response = await client.post("/login", json=payload)

    assert response.status_code == 200
    assert "access_token" in response.json()


@pytest.mark.asyncio
async def test_login_wrong_password(client, registered_user):
    payload = {
        "username": registered_user["username"],
        "password": "wrong_password",
    }

    response = await client.post("/login", json=payload)

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_profile_authorized(client, registered_user, auth_headers):
    response = await client.get("/profile", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {
        "username": registered_user["username"],
        "email": registered_user["email"],
        "name": registered_user["name"],
    }


@pytest.mark.asyncio
async def test_get_profile_unauthorized(client):
    response = await client.get("/profile")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_update_profile_authorized(client, registered_user, auth_headers):
    new_data = {
        "email": f"updated_{uuid.uuid4().hex[:8]}@example.com",
        "name": "Updated Test User",
    }

    response = await client.put("/profile", headers=auth_headers, json=new_data)

    assert response.status_code == 200
    assert response.json() == {
        "username": registered_user["username"],
        "email": new_data["email"],
        "name": new_data["name"],
    }

    get_response = await client.get("/profile", headers=auth_headers)
    assert get_response.status_code == 200
    assert get_response.json()["email"] == new_data["email"]
    assert get_response.json()["name"] == new_data["name"]


@pytest.mark.asyncio
async def test_update_profile_unauthorized(client):
    response = await client.put(
        "/profile",
        json={"email": "unauthorized@example.com", "name": "No Auth"},
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_update_profile_invalid_payload(client, auth_headers):
    response = await client.put(
        "/profile",
        headers=auth_headers,
        json={"email": "invalid-email", "name": ""},
    )

    assert response.status_code == 422