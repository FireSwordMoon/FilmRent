import pytest
from httpx import AsyncClient

from app.core.config import settings


@pytest.mark.asyncio
async def test_register_and_login_flow(client: AsyncClient) -> None:
    register_payload = {
        "email": "operator@filmrent.pl",
        "password": "StrongPassword123!",
        "full_name": "Jan Operator",
        "role": "PRACOWNIK",
    }
    resp = await client.post("/api/v1/auth/register", json=register_payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == register_payload["email"]
    assert data["role"] == "PRACOWNIK"
    assert data["is_admin"] is False

    dup_resp = await client.post("/api/v1/auth/register", json=register_payload)
    assert dup_resp.status_code == 409

    login_resp = await client.post(
        "/api/v1/auth/login",
        data={
            "username": register_payload["email"],
            "password": register_payload["password"],
        },
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    me_resp = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == register_payload["email"]


@pytest.mark.asyncio
async def test_login_invalid_credentials(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/login",
        data={"username": "missing@filmrent.pl", "password": "wrong"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_rbac_enforcement_when_require_auth_enabled(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "REQUIRE_AUTH", True)

    unauth = await client.get("/api/v1/raporty/popularnosc")
    assert unauth.status_code == 401

    reg_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "pracownik@filmrent.pl",
            "password": "StrongPassword123!",
            "full_name": "Anna Pracownik",
            "role": "PRACOWNIK",
        },
    )
    assert reg_resp.status_code == 201
    login_resp = await client.post(
        "/api/v1/auth/login",
        data={
            "username": "pracownik@filmrent.pl",
            "password": "StrongPassword123!",
        },
    )
    token = login_resp.json()["access_token"]

    # PRACOWNIK cannot access MENEDZER-only analytics endpoint
    forbidden = await client.get(
        "/api/v1/raporty/popularnosc",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert forbidden.status_code == 403

    # PRACOWNIK can access client endpoints
    allowed = await client.get(
        "/api/v1/klienci/",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert allowed.status_code == 200
