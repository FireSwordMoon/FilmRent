# FilmRent — Backend REST API (Etap 3)

System zarządzania wypożyczalnią filmów (**Politechnika Wrocławska — Bazy Danych**).  
Autorzy: **Marcel Szweda (280097)**, **Franciszek Waliduda (284165)**.

---

## 1. Architektura i Stos Technologiczny

Backend został zaprojektowany w trójwarstwowej architekturze (Routing API → Serwisy Biznesowe → Modele ORM SQLAlchemy 2.0) w pełnej zgodności ze schematem **11 tabel w 3. postaci normalnej (3NF)** z Etapu 2:

- **Framework:** FastAPI + Uvicorn
- **ORM & Migracje:** SQLAlchemy 2.0 + Alembic
- **Walidacja & Konfiguracja:** Pydantic v2 + `pydantic-settings`
- **Baza danych:** PostgreSQL 16 (lokalna instalacja bez Dockera)
- **Autoryzacja:** JWT (`PyJWT`) + `bcrypt` z obsługą ról (`PRACOWNIK`, `MENEDZER`, `ADMIN`)
- **Dokumentacja API:** OpenAPI / Swagger (`/docs`), ReDoc (`/redoc`) oraz kolekcja Postman (`docs/FilmRent.postman_collection.json`)
- **Testy:** `pytest` + `pytest-asyncio` + `httpx.AsyncClient`

### Struktura katalogów

```text
filmrent/
├── alembic/                              # Konfiguracja migracji Alembic
├── app/
│   ├── api/
│   │   ├── deps.py                       # Sesja DB (get_db) oraz autoryzacja JWT/RBAC
│   │   └── v1/
│   │       ├── endpoints/
│   │       │   ├── auth.py               # /register, /login
│   │       │   ├── users.py              # /users/me
│   │       │   ├── klienci.py            # CRUD klientów, historia wypożyczeń
│   │       │   ├── katalog.py            # Cenniki, nośniki, gatunki, osoby, filmy, egzemplarze, import API
│   │       │   ├── transakcje.py         # T1 wypożyczenie, T2 zwrot + kara 1:1, rezerwacje, opłacanie kar
│   │       │   └── raporty.py            # T3 ranking popularności oraz monitoring zaległości
│   │       └── router.py                 # Agregacja routerów pod /api/v1
│   ├── core/                             # config.py, database.py, security.py
│   ├── models/                           # 11 tabel domenowych 3NF (z jawną relacją 1:1 oplata_karna) + users
│   ├── schemas/                          # Schematy Pydantic v2 z walidacją danych wejściowych
│   ├── services/                         # Logika transakcyjna, raporty i import zewnętrzny
│   └── main.py                           # Entrypoint FastAPI + CORS + Swagger metadata
├── docs/
│   └── FilmRent.postman_collection.json  # Gotowa kolekcja do importu w Postman / Insomnia
├── scripts/
│   └── seed_db.py                        # Skrypt zasilający bazę danymi testowymi
├── sql/
│   └── init_db.sql                       # Pełny skrypt DDL PostgreSQL (tabele, indeksy, triggery, procedury, widoki)
└── tests/                                # Testy automatyczne pytest
```

---

## 2. Schemat Bazy Danych (11 Tabel 3NF)

1. `kategoria_cenowa` — słownik stawek dobowych (`stawka_doba > 0`)
2. `typ_nosnika` — słownik nośników DVD/Blu-ray/4K (`mnoznik_ceny > 0`)
3. `gatunek` — słownik gatunków filmowych
4. `osoba` — słownik reżyserów i aktorów
5. `film` — katalog filmów (`1:N` z `kategoria_cenowa`)
6. `film_gatunek` — tabela łącząca `N:M`
7. `film_osoba` — tabela łącząca `N:M` z rolą (`REŻYSER` / `AKTOR`)
8. `klient` — dane klientów, limity wypożyczeń (`1..20`) i blokady
9. `egzemplarz` — fizyczne nośniki z kodem kreskowym i statusem (`DOSTEPNY`, `WYPOZYCZONY`, `ZAREZERWOWANY`, `USZKODZONY`)
10. `wypozyczenie` — transakcje wypożyczeń (`1:N` z `klient` i `egzemplarz`)
11. **`oplata_karna`** — jawna relacja **`1:1`** z `wypozyczenie` (`id_wypozyczenie UNIQUE`, `kwota > 0`, `is_paid`)

Dodatkowo w `sql/init_db.sql` znajdują się:
- Triggery `BEFORE UPDATE` aktualizujące `updated_at`
- Funkcja `fn_stawka_dobowa` oraz procedura składowana `sp_oplac_kare`
- Widoki `v_raport_popularnosci` oraz `v_zalegle_wypozyczenia`

---

## 3. Kluczowe Transakcje i Reguły Walidacyjne

- **Transakcja T1 (`POST /api/v1/transakcje/wypozyczenie`):**
  - Blokada wierszy `SELECT ... FOR UPDATE` na rekordzie klienta i egzemplarza (brak wyścigów / podwójnego wypożyczenia — WNF.02)
  - Weryfikacja blokady konta (`403`), nieopłaconych kar z tabeli `oplata_karna` (`409`), przekroczenia limitu (`409`), przetrzymanych egzemplarzy (`409`) oraz statusu nośnika (`409`)
  - Automatyczne wyliczenie kwoty `NUMERIC(6,2)` (`stawka_doba * mnoznik_ceny * liczba_dni`)
- **Transakcja T2 (`POST /api/v1/transakcje/zwrot`):**
  - Walidacja daty zwrotu względem daty wypożyczenia (`422`)
  - W przypadku opóźnienia: atomowe utworzenie rekordu w `oplata_karna` (`1:1`, `kwota = stawka_dobowa * 1.50 * dni_opoznienia`, `is_paid = FALSE`)
  - Zmiana statusu nośnika na `DOSTEPNY` lub `USZKODZONY`
- **Transakcja T3 (`GET /api/v1/raporty/popularnosc`):**
  - Złączenie wielotabelowe (`JOIN`, `LEFT JOIN oplata_karna`, `GROUP BY`, `HAVING COUNT >= min_wypozyczen`) z filtrowaniem po zakresie dat, gatunku, typie nośnika i reżyserze
- **Integracja z zewnętrznym API (`POST /api/v1/katalog/import-zewnetrzny`):**
  - Pobiera metadane filmowe (tytuł, rok, gatunek, reżyser) z publicznego **iTunes Search API** (bez klucza API) i zasila katalog.

---

## 4. Uruchomienie Lokalnie

### Instalacja zależności
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### Konfiguracja lokalnego PostgreSQL 16 (bez Dockera)

1. **Zainstaluj PostgreSQL 16** (na Windowsie przez instalator PostgreSQL lub w WSL2 Ubuntu):
   - **WSL2 / Ubuntu:**
     ```bash
     sudo apt-get update && sudo apt-get install -y postgresql postgresql-contrib
     sudo service postgresql start
     ```
2. **Utwórz użytkownika, bazę główną (`filmrent_db`) oraz bazę testową (`filmrent_test_db`):**
   ```sql
   CREATE USER filmrent_user WITH PASSWORD 'filmrent_password';
   CREATE DATABASE filmrent_db OWNER filmrent_user;
   CREATE DATABASE filmrent_test_db OWNER filmrent_user;
   ```
   *(Na Windowsie możesz wykonać te 3 polecenia w `SQL Shell (psql)` lub w **pgAdmin**; na Ubuntu przez `sudo -u postgres psql -c "..."`.)*
3. **Załaduj schemat 11 tabel, triggerów, widoków i procedur:**
   ```bash
   PGPASSWORD=filmrent_password psql -h localhost -U filmrent_user -d filmrent_db -f sql/init_db.sql
   ```
   *(Alternatywnie na Windowsie w PowerShell: `$env:PGPASSWORD="filmrent_password"; psql -h localhost -U filmrent_user -d filmrent_db -f sql\init_db.sql`)*

### Zasilenie bazy, uruchomienie serwera i testy
```bash
python scripts/seed_db.py
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- Kolekcja Postman: zaimportuj [docs/FilmRent.postman_collection.json](docs/FilmRent.postman_collection.json)
- Wymuszenie autoryzacji JWT/RBAC na wszystkich endpointach biznesowych: ustaw `REQUIRE_AUTH=true` w `.env`.

### Testy automatyczne
Testy używają odizolowanej bazy `filmrent_test_db` (zdefiniowanej w `TEST_DATABASE_URL` w `.env`):
```bash
pytest -v
```
