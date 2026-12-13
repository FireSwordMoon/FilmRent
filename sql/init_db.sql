CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 0. Konta operatorów systemu (Pracownik / Menedżer / Admin)
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(120) NOT NULL UNIQUE,
    hashed_password VARCHAR(255) NOT NULL,
    full_name VARCHAR(140) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'PRACOWNIK'
        CHECK (role IN ('PRACOWNIK', 'MENEDZER', 'ADMIN')),
    is_admin BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 1. Słownik Kategorii Cenowych
CREATE TABLE IF NOT EXISTS kategoria_cenowa (
    id_kategoria SERIAL PRIMARY KEY,
    nazwa VARCHAR(50) NOT NULL UNIQUE,
    stawka_doba NUMERIC(6, 2) NOT NULL CHECK (stawka_doba > 0),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

-- 2. Słownik Typów Nośników
CREATE TABLE IF NOT EXISTS typ_nosnika (
    id_typ_nosnika SERIAL PRIMARY KEY,
    nazwa VARCHAR(50) NOT NULL UNIQUE,
    mnoznik_ceny NUMERIC(4, 2) NOT NULL DEFAULT 1.00 CHECK (mnoznik_ceny > 0),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

-- 3. Słownik Gatunków
CREATE TABLE IF NOT EXISTS gatunek (
    id_gatunek SERIAL PRIMARY KEY,
    nazwa VARCHAR(50) NOT NULL UNIQUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

-- 4. Słownik Osobowy (Aktorzy / Reżyserzy)
CREATE TABLE IF NOT EXISTS osoba (
    id_osoba SERIAL PRIMARY KEY,
    imie VARCHAR(60) NOT NULL,
    nazwisko VARCHAR(80) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

-- 5. Katalog Filmów
CREATE TABLE IF NOT EXISTS film (
    id_film SERIAL PRIMARY KEY,
    id_kategoria INT NOT NULL REFERENCES kategoria_cenowa(id_kategoria) ON DELETE RESTRICT,
    tytul VARCHAR(150) NOT NULL,
    rok_premiery INT NOT NULL CHECK (rok_premiery BETWEEN 1888 AND 2100),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

-- 6. Tabela Łącząca Film - Gatunek (Relacja N:M)
CREATE TABLE IF NOT EXISTS film_gatunek (
    id_film INT NOT NULL REFERENCES film(id_film) ON DELETE CASCADE,
    id_gatunek INT NOT NULL REFERENCES gatunek(id_gatunek) ON DELETE RESTRICT,
    PRIMARY KEY (id_film, id_gatunek)
);

-- 7. Tabela Łącząca Film - Osoba (Relacja N:M z rolą)
CREATE TABLE IF NOT EXISTS film_osoba (
    id_film INT NOT NULL REFERENCES film(id_film) ON DELETE CASCADE,
    id_osoba INT NOT NULL REFERENCES osoba(id_osoba) ON DELETE RESTRICT,
    rola VARCHAR(20) NOT NULL CHECK (rola IN ('REŻYSER', 'REZYSER', 'AKTOR')),
    PRIMARY KEY (id_film, id_osoba, rola)
);

-- 8. Klienci Wypożyczalni
CREATE TABLE IF NOT EXISTS klient (
    id_klient SERIAL PRIMARY KEY,
    imie VARCHAR(60) NOT NULL,
    nazwisko VARCHAR(80) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    telefon VARCHAR(20) NOT NULL,
    limit_wypozyczen INT NOT NULL DEFAULT 5 CHECK (limit_wypozyczen BETWEEN 1 AND 20),
    czy_zablokowany BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

-- 9. Fizyczne Egzemplarze Nośników
CREATE TABLE IF NOT EXISTS egzemplarz (
    id_egzemplarz SERIAL PRIMARY KEY,
    id_film INT NOT NULL REFERENCES film(id_film) ON DELETE RESTRICT,
    id_typ_nosnika INT NOT NULL REFERENCES typ_nosnika(id_typ_nosnika) ON DELETE RESTRICT,
    kod_kreskowy VARCHAR(50) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL DEFAULT 'DOSTEPNY'
        CHECK (status IN ('DOSTEPNY', 'WYPOZYCZONY', 'ZAREZERWOWANY', 'USZKODZONY')),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

-- 10. Tabela Transakcyjna Wypożyczeń (Relacja 1:N z klient i egzemplarz)
CREATE TABLE IF NOT EXISTS wypozyczenie (
    id_wypozyczenie SERIAL PRIMARY KEY,
    id_egzemplarz INT NOT NULL REFERENCES egzemplarz(id_egzemplarz) ON DELETE RESTRICT,
    id_klient INT NOT NULL REFERENCES klient(id_klient) ON DELETE RESTRICT,
    data_wypozyczenia DATE NOT NULL DEFAULT CURRENT_DATE,
    planowana_data DATE NOT NULL,
    data_zwrotu DATE NULL,
    koszt_stawka NUMERIC(6, 2) NOT NULL CHECK (koszt_stawka >= 0),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT chk_daty_wypozyczenia CHECK (planowana_data >= data_wypozyczenia),
    CONSTRAINT chk_data_zwrotu CHECK (data_zwrotu IS NULL OR data_zwrotu >= data_wypozyczenia)
);

-- 11. Opłaty Karne (Jawna Relacja 1:1 z wypozyczenie)
CREATE TABLE IF NOT EXISTS oplata_karna (
    id_kara SERIAL PRIMARY KEY,
    id_wypozyczenie INT NOT NULL UNIQUE REFERENCES wypozyczenie(id_wypozyczenie) ON DELETE RESTRICT,
    kwota NUMERIC(6, 2) NOT NULL CHECK (kwota > 0),
    is_paid BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

-- Indeksy wydajnościowe (WNF.01, WNF.05)
CREATE INDEX IF NOT EXISTS idx_film_tytul ON film(tytul);
CREATE INDEX IF NOT EXISTS idx_egzemplarz_status ON egzemplarz(status);
CREATE INDEX IF NOT EXISTS idx_egzemplarz_film ON egzemplarz(id_film);
CREATE INDEX IF NOT EXISTS idx_wypozyczenie_klient_aktywne ON wypozyczenie(id_klient) WHERE data_zwrotu IS NULL;
CREATE INDEX IF NOT EXISTS idx_wypozyczenie_daty ON wypozyczenie(data_wypozyczenia);
CREATE INDEX IF NOT EXISTS idx_oplata_karna_nieoplacone ON oplata_karna(is_paid) WHERE is_paid = FALSE;

-- Triggery automatycznej aktualizacji pola updated_at
DROP TRIGGER IF EXISTS trg_users_upd ON users;
CREATE TRIGGER trg_users_upd BEFORE UPDATE ON users FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS trg_kategoria_upd ON kategoria_cenowa;
CREATE TRIGGER trg_kategoria_upd BEFORE UPDATE ON kategoria_cenowa FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS trg_nosnik_upd ON typ_nosnika;
CREATE TRIGGER trg_nosnik_upd BEFORE UPDATE ON typ_nosnika FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS trg_gatunek_upd ON gatunek;
CREATE TRIGGER trg_gatunek_upd BEFORE UPDATE ON gatunek FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS trg_osoba_upd ON osoba;
CREATE TRIGGER trg_osoba_upd BEFORE UPDATE ON osoba FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS trg_film_upd ON film;
CREATE TRIGGER trg_film_upd BEFORE UPDATE ON film FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS trg_klient_upd ON klient;
CREATE TRIGGER trg_klient_upd BEFORE UPDATE ON klient FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS trg_egzemplarz_upd ON egzemplarz;
CREATE TRIGGER trg_egzemplarz_upd BEFORE UPDATE ON egzemplarz FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS trg_wypozyczenie_upd ON wypozyczenie;
CREATE TRIGGER trg_wypozyczenie_upd BEFORE UPDATE ON wypozyczenie FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS trg_oplata_karna_upd ON oplata_karna;
CREATE TRIGGER trg_oplata_karna_upd BEFORE UPDATE ON oplata_karna FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Funkcja i procedura składowana PostgreSQL
CREATE OR REPLACE FUNCTION fn_stawka_dobowa(p_id_film INT, p_id_typ_nosnika INT)
RETURNS NUMERIC(6, 2) AS $$
DECLARE
    v_stawka NUMERIC(6, 2);
BEGIN
    SELECT ROUND((kc.stawka_doba * tn.mnoznik_ceny)::NUMERIC, 2)
    INTO v_stawka
    FROM film f
    JOIN kategoria_cenowa kc ON f.id_kategoria = kc.id_kategoria
    JOIN typ_nosnika tn ON tn.id_typ_nosnika = p_id_typ_nosnika
    WHERE f.id_film = p_id_film AND f.is_active = TRUE AND tn.is_active = TRUE;

    RETURN v_stawka;
END;
$$ LANGUAGE plpgsql STABLE;

CREATE OR REPLACE PROCEDURE sp_oplac_kare(p_id_kara INT)
LANGUAGE plpgsql AS $$
BEGIN
    UPDATE oplata_karna
    SET is_paid = TRUE, updated_at = CURRENT_TIMESTAMP
    WHERE id_kara = p_id_kara AND is_paid = FALSE AND is_active = TRUE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Nie znaleziono nieopłaconej kary o ID=%', p_id_kara;
    END IF;
END;
$$;

-- Widok raportowy T3 (Etap 2 sekcja 8.3)
CREATE OR REPLACE VIEW v_raport_popularnosci AS
SELECT
    f.id_film,
    f.tytul,
    f.rok_premiery,
    COALESCE(STRING_AGG(DISTINCT g.nazwa, ', '), 'Brak gatunku') AS gatunki,
    COALESCE(STRING_AGG(DISTINCT o.imie || ' ' || o.nazwisko, ', '), 'Brak danych') AS rezyser,
    COUNT(DISTINCT w.id_wypozyczenie) AS liczba_wypozyczen,
    COALESCE(SUM(w.koszt_stawka), 0.00) AS przychod_podstawowy,
    COALESCE(SUM(ok.kwota), 0.00) AS przychod_kary,
    COALESCE(SUM(w.koszt_stawka), 0.00) + COALESCE(SUM(ok.kwota), 0.00) AS laczny_przychod
FROM film f
JOIN egzemplarz e ON f.id_film = e.id_film
JOIN wypozyczenie w ON e.id_egzemplarz = w.id_egzemplarz
LEFT JOIN oplata_karna ok ON w.id_wypozyczenie = ok.id_wypozyczenie AND ok.is_active = TRUE
LEFT JOIN film_gatunek fg ON f.id_film = fg.id_film
LEFT JOIN gatunek g ON fg.id_gatunek = g.id_gatunek
LEFT JOIN film_osoba fo ON f.id_film = fo.id_film AND fo.rola IN ('REŻYSER', 'REZYSER')
LEFT JOIN osoba o ON fo.id_osoba = o.id_osoba
WHERE w.is_active = TRUE
GROUP BY f.id_film, f.tytul, f.rok_premiery
HAVING COUNT(DISTINCT w.id_wypozyczenie) >= 1;

-- Widok zaległych zwrotów i nieopłaconych kar
CREATE OR REPLACE VIEW v_zalegle_wypozyczenia AS
SELECT
    w.id_wypozyczenie,
    k.id_klient,
    k.imie || ' ' || k.nazwisko AS klient,
    k.email,
    e.kod_kreskowy,
    f.tytul,
    w.data_wypozyczenia,
    w.planowana_data,
    w.data_zwrotu,
    GREATEST(0, CURRENT_DATE - w.planowana_data) AS dni_po_terminie,
    ok.id_kara,
    COALESCE(ok.kwota, 0.00) AS kwota_kary,
    COALESCE(ok.is_paid, TRUE) AS kara_oplacona
FROM wypozyczenie w
JOIN klient k ON w.id_klient = k.id_klient
JOIN egzemplarz e ON w.id_egzemplarz = e.id_egzemplarz
JOIN film f ON e.id_film = f.id_film
LEFT JOIN oplata_karna ok ON w.id_wypozyczenie = ok.id_wypozyczenie
WHERE w.is_active = TRUE
  AND ((w.data_zwrotu IS NULL AND w.planowana_data < CURRENT_DATE) OR (ok.id_kara IS NOT NULL AND ok.is_paid = FALSE));
