from datetime import date, timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_rental_return_1to1_penalty_blocks_next_rental_until_paid(
    client: AsyncClient, seeded_catalog: dict[str, int]
) -> None:
    id_klient = seeded_catalog["id_klient"]

    # T1: Rent FR-BR-001 for 2 days (rate = 10.00 * 1.50 = 15.00/day -> 30.00 total)
    rent_resp = await client.post(
        "/api/v1/transakcje/wypozyczenie",
        json={
            "id_klient": id_klient,
            "kod_kreskowy": "fr-br-001",
            "liczba_dni": 2,
        },
    )
    assert rent_resp.status_code == 201
    rent_data = rent_resp.json()
    assert rent_data["kod_kreskowy"] == "FR-BR-001"
    assert Decimal(rent_data["koszt_stawka"]) == Decimal("30.00")

    # Limit of 1 reached -> second rental fails with 409
    limit_resp = await client.post(
        "/api/v1/transakcje/wypozyczenie",
        json={
            "id_klient": id_klient,
            "kod_kreskowy": "FR-BR-002",
            "liczba_dni": 1,
        },
    )
    assert limit_resp.status_code == 409

    # T2: Return 2 days late -> creates 1:1 oplata_karna = 15.00 * 1.50 * 2 = 45.00 (unpaid)
    late_date = date.today() + timedelta(days=4)
    return_resp = await client.post(
        "/api/v1/transakcje/zwrot",
        json={
            "kod_kreskowy": "FR-BR-001",
            "faktyczna_data_zwrotu": late_date.isoformat(),
            "czy_uszkodzony": False,
        },
    )
    assert return_resp.status_code == 200
    ret_data = return_resp.json()
    assert ret_data["dni_opoznienia"] == 2
    assert ret_data["id_kara"] is not None
    assert Decimal(ret_data["oplata_karna"]) == Decimal("45.00")
    assert ret_data["kara_oplacona"] is False
    assert Decimal(ret_data["do_zaplaty_razem"]) == Decimal("75.00")
    assert ret_data["nowy_status_nosnika"] == "DOSTEPNY"

    # Unpaid penalty blocks new rental (Etap 1 acceptance criterion)
    blocked_by_debt = await client.post(
        "/api/v1/transakcje/wypozyczenie",
        json={
            "id_klient": id_klient,
            "kod_kreskowy": "FR-BR-002",
            "liczba_dni": 1,
        },
    )
    assert blocked_by_debt.status_code == 409

    # Settle the penalty
    pay_resp = await client.post(f"/api/v1/transakcje/kary/{ret_data['id_kara']}/oplac")
    assert pay_resp.status_code == 200
    assert pay_resp.json()["is_paid"] is True

    # Paying twice fails with 409
    dup_pay = await client.post(f"/api/v1/transakcje/kary/{ret_data['id_kara']}/oplac")
    assert dup_pay.status_code == 409

    # Now client can rent again
    ok_rent = await client.post(
        "/api/v1/transakcje/wypozyczenie",
        json={
            "id_klient": id_klient,
            "kod_kreskowy": "FR-BR-002",
            "liczba_dni": 1,
        },
    )
    assert ok_rent.status_code == 201

    # T3: Popularity report reflects both rentals + penalty
    report_resp = await client.get(
        "/api/v1/raporty/popularnosc",
        params={"gatunek": "Sci-Fi", "typ_nosnika": "Blu-ray"},
    )
    assert report_resp.status_code == 200
    report = report_resp.json()
    assert report["suma_wypozyczen"] == 2
    assert Decimal(report["suma_przychodow"]) == Decimal("90.00")
    assert report["ranking"][0]["tytul"] == "Diuna: Część Druga"


@pytest.mark.asyncio
async def test_reservation_fulfill_and_cancel(
    client: AsyncClient, seeded_catalog: dict[str, int]
) -> None:
    id_klient = seeded_catalog["id_klient"]

    res_resp = await client.post("/api/v1/transakcje/rezerwacja/FR-BR-002")
    assert res_resp.status_code == 200
    assert res_resp.json()["status"] == "ZAREZERWOWANY"

    # Normal rental without z_rezerwacji=True is blocked
    rent_resp = await client.post(
        "/api/v1/transakcje/wypozyczenie",
        json={
            "id_klient": id_klient,
            "kod_kreskowy": "FR-BR-002",
            "liczba_dni": 3,
        },
    )
    assert rent_resp.status_code == 409

    # Cancel reservation -> back to DOSTEPNY
    cancel_resp = await client.delete("/api/v1/transakcje/rezerwacja/FR-BR-002")
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "DOSTEPNY"

    # Re-reserve and fulfill with z_rezerwacji=True
    await client.post("/api/v1/transakcje/rezerwacja/FR-BR-002")
    fulfill_resp = await client.post(
        "/api/v1/transakcje/wypozyczenie",
        json={
            "id_klient": id_klient,
            "kod_kreskowy": "FR-BR-002",
            "liczba_dni": 2,
            "z_rezerwacji": True,
        },
    )
    assert fulfill_resp.status_code == 201


@pytest.mark.asyncio
async def test_damaged_return_and_invalid_return_date(
    client: AsyncClient, seeded_catalog: dict[str, int]
) -> None:
    await client.post(
        "/api/v1/transakcje/wypozyczenie",
        json={
            "id_klient": seeded_catalog["id_klient"],
            "kod_kreskowy": "FR-BR-001",
            "liczba_dni": 3,
        },
    )

    invalid_date = (date.today() - timedelta(days=1)).isoformat()
    bad_ret = await client.post(
        "/api/v1/transakcje/zwrot",
        json={
            "kod_kreskowy": "FR-BR-001",
            "faktyczna_data_zwrotu": invalid_date,
        },
    )
    assert bad_ret.status_code == 422

    damaged_ret = await client.post(
        "/api/v1/transakcje/zwrot",
        json={
            "kod_kreskowy": "FR-BR-001",
            "faktyczna_data_zwrotu": date.today().isoformat(),
            "czy_uszkodzony": True,
        },
    )
    assert damaged_ret.status_code == 200
    assert damaged_ret.json()["nowy_status_nosnika"] == "USZKODZONY"
    assert damaged_ret.json()["id_kara"] is None
    assert Decimal(damaged_ret.json()["oplata_karna"]) == Decimal("0.00")


@pytest.mark.asyncio
async def test_overdue_report(
    client: AsyncClient, seeded_catalog: dict[str, int]
) -> None:
    await client.post(
        "/api/v1/transakcje/wypozyczenie",
        json={
            "id_klient": seeded_catalog["id_klient"],
            "kod_kreskowy": "FR-BR-001",
            "liczba_dni": 1,
        },
    )
    # Return late so an unpaid penalty appears in /zaleglosci
    await client.post(
        "/api/v1/transakcje/zwrot",
        json={
            "kod_kreskowy": "FR-BR-001",
            "faktyczna_data_zwrotu": (date.today() + timedelta(days=3)).isoformat(),
        },
    )

    resp = await client.get("/api/v1/raporty/zaleglosci")
    assert resp.status_code == 200
    body = resp.json()
    assert body["liczba_nieoplaconych_kar"] == 1
    assert Decimal(body["laczna_kwota_nieoplaconych_kar"]) == Decimal("45.00")
