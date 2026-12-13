import pytest
from httpx import AsyncClient

from app.services import external_import_service


@pytest.mark.asyncio
async def test_dictionary_and_film_crud(
    client: AsyncClient, seeded_catalog: dict[str, int]
) -> None:
    # Pricing category CRUD + duplicate check
    kat_resp = await client.post(
        "/api/v1/katalog/kategorie",
        json={"nazwa": "Super Hit", "stawka_doba": "18.00"},
    )
    assert kat_resp.status_code == 201
    kat_id = kat_resp.json()["id_kategoria"]

    dup_kat = await client.post(
        "/api/v1/katalog/kategorie",
        json={"nazwa": "super hit", "stawka_doba": "18.00"},
    )
    assert dup_kat.status_code == 409

    # Media type CRUD
    nosnik_resp = await client.post(
        "/api/v1/katalog/nosniki",
        json={"nazwa": "4K Ultra HD", "mnoznik_ceny": "2.00"},
    )
    assert nosnik_resp.status_code == 201
    nosnik_id = nosnik_resp.json()["id_typ_nosnika"]

    # Create film with invalid relation returns 404 (not 500)
    bad_film = await client.post(
        "/api/v1/katalog/filmy",
        json={
            "tytul": "Nieistniejący Gatunek",
            "rok_premiery": 2020,
            "id_kategoria": kat_id,
            "gatunki_ids": [9999],
        },
    )
    assert bad_film.status_code == 404

    # Create valid film and copy
    film_resp = await client.post(
        "/api/v1/katalog/filmy",
        json={
            "tytul": "  Incepcja  ",
            "rok_premiery": 2010,
            "id_kategoria": kat_id,
            "gatunki_ids": [seeded_catalog["id_gatunek"]],
            "rezyserzy_ids": [seeded_catalog["id_osoba"]],
        },
    )
    assert film_resp.status_code == 201
    film_id = film_resp.json()["id_film"]
    assert film_resp.json()["tytul"] == "Incepcja"

    copy_resp = await client.post(
        "/api/v1/katalog/egzemplarze",
        json={
            "id_film": film_id,
            "id_typ_nosnika": nosnik_id,
            "kod_kreskowy": "fr-4k-901",
        },
    )
    assert copy_resp.status_code == 201
    assert copy_resp.json()["kod_kreskowy"] == "FR-4K-901"

    # Cannot manually mark copy as WYPOZYCZONY
    bad_status = await client.patch(
        "/api/v1/katalog/egzemplarze/FR-4K-901/status",
        json={"status": "WYPOZYCZONY"},
    )
    assert bad_status.status_code == 409

    # Search movies
    search_resp = await client.get(
        "/api/v1/katalog/filmy", params={"tytul": "Incep", "tylko_dostepne": True}
    )
    assert search_resp.status_code == 200
    assert len(search_resp.json()) == 1
    assert search_resp.json()[0]["dostepne_egzemplarze"] == 1


@pytest.mark.asyncio
async def test_external_itunes_import_mocked(
    client: AsyncClient,
    seeded_catalog: dict[str, int],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class DummyResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "results": [
                    {
                        "trackName": "Interstellar",
                        "releaseDate": "2014-11-07T08:00:00Z",
                        "primaryGenreName": "Sci-Fi",
                        "artistName": "Christopher Nolan",
                    },
                    {
                        "trackName": "Diuna: Część Druga",
                        "releaseDate": "2024-03-01T08:00:00Z",
                        "primaryGenreName": "Sci-Fi",
                        "artistName": "Denis Villeneuve",
                    },
                ]
            }

    class DummyClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self) -> "DummyClient":
            return self

        def __exit__(self, *args) -> None:
            return None

        def get(self, *args, **kwargs) -> DummyResponse:
            return DummyResponse()

    monkeypatch.setattr(external_import_service.httpx, "Client", DummyClient)

    resp = await client.post(
        "/api/v1/katalog/import-zewnetrzny",
        json={
            "zapytanie": "Interstellar",
            "limit": 2,
            "id_kategoria": seeded_catalog["id_kategoria"],
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert len(data["zaimportowane_filmy"]) == 1
    assert data["zaimportowane_filmy"][0]["tytul"] == "Interstellar"
    assert "Diuna: Część Druga (2024)" in data["pominiete_duplikaty"]
