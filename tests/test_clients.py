import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_client_lifecycle_and_validation(
    client: AsyncClient, seeded_catalog: dict[str, int]
) -> None:
    # Create with whitespace + mixed case -> normalized
    create_resp = await client.post(
        "/api/v1/klienci/",
        json={
            "imie": "  łukasz ",
            "nazwisko": "  żółć-nowak ",
            "email": "Lukasz.Nowak@Example.COM",
            "telefon": "+48 600 700 800",
            "limit_wypozyczen": 3,
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["imie"] == "Łukasz"
    assert created["email"] == "lukasz.nowak@example.com"

    # Duplicate email returns 409
    dup_resp = await client.post(
        "/api/v1/klienci/",
        json={
            "imie": "Jan",
            "nazwisko": "Inny",
            "email": "lukasz.nowak@example.com",
            "telefon": "+48 600 700 801",
        },
    )
    assert dup_resp.status_code == 409

    # Rent an item to test soft-delete guard
    id_klient = created["id_klient"]
    await client.post(
        "/api/v1/transakcje/wypozyczenie",
        json={
            "id_klient": id_klient,
            "kod_kreskowy": "FR-BR-001",
            "liczba_dni": 2,
        },
    )

    del_blocked = await client.delete(f"/api/v1/klienci/{id_klient}")
    assert del_blocked.status_code == 409

    # History endpoint lists active rental
    hist_resp = await client.get(
        f"/api/v1/klienci/{id_klient}/wypozyczenia",
        params={"tylko_aktywne": True},
    )
    assert hist_resp.status_code == 200
    assert len(hist_resp.json()) == 1

    # Return item, then soft-delete succeeds
    await client.post(
        "/api/v1/transakcje/zwrot",
        json={"kod_kreskowy": "FR-BR-001"},
    )
    del_ok = await client.delete(f"/api/v1/klienci/{id_klient}")
    assert del_ok.status_code == 200
