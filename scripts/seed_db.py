"""Database seeding script for FilmRent (11-table 3NF schema)."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
import sys

# Allow running directly as `python scripts/seed_db.py` from repo root
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.core.database import SessionLocal  # noqa: E402
from app.core.security import get_password_hash  # noqa: E402
from app.models import (  # noqa: E402
    Egzemplarz,
    Film,
    FilmGatunek,
    FilmOsoba,
    Gatunek,
    KategoriaCenowa,
    Klient,
    OplataKarna,
    Osoba,
    TypNosnika,
    User,
    Wypozyczenie,
)


def seed_database() -> None:
    """Populate PostgreSQL database with sample catalog, clients, rentals, penalties, and users."""
    db = SessionLocal()
    try:
        if not db.query(User).first():
            db.add_all(
                [
                    User(
                        email="admin@filmrent.pl",
                        hashed_password=get_password_hash("Admin1234!"),
                        full_name="Administrator FilmRent",
                        role="ADMIN",
                        is_admin=True,
                        is_active=True,
                    ),
                    User(
                        email="menedzer@filmrent.pl",
                        hashed_password=get_password_hash("Menedzer1234!"),
                        full_name="Menedżer Wypożyczalni",
                        role="MENEDZER",
                        is_admin=False,
                        is_active=True,
                    ),
                    User(
                        email="operator@filmrent.pl",
                        hashed_password=get_password_hash("Operator1234!"),
                        full_name="Pracownik Obsługi",
                        role="PRACOWNIK",
                        is_admin=False,
                        is_active=True,
                    ),
                ]
            )
            db.flush()

        if db.query(KategoriaCenowa).first():
            db.commit()
            print("Baza zawiera już dane katalogowe.")
            return

        kat_nowosc = KategoriaCenowa(nazwa="Nowość", stawka_doba=Decimal("12.00"))
        kat_standard = KategoriaCenowa(nazwa="Standard", stawka_doba=Decimal("8.00"))
        kat_klasyka = KategoriaCenowa(nazwa="Klasyka", stawka_doba=Decimal("6.00"))
        db.add_all([kat_nowosc, kat_standard, kat_klasyka])
        db.flush()

        nosnik_dvd = TypNosnika(nazwa="DVD", mnoznik_ceny=Decimal("1.00"))
        nosnik_bluray = TypNosnika(nazwa="Blu-ray", mnoznik_ceny=Decimal("1.50"))
        nosnik_4k = TypNosnika(nazwa="4K Ultra HD", mnoznik_ceny=Decimal("2.00"))
        db.add_all([nosnik_dvd, nosnik_bluray, nosnik_4k])
        db.flush()

        g_scifi = Gatunek(nazwa="Sci-Fi")
        g_akcja = Gatunek(nazwa="Akcja")
        g_przygodowy = Gatunek(nazwa="Przygodowy")
        db.add_all([g_scifi, g_akcja, g_przygodowy])
        db.flush()

        o_nolan = Osoba(imie="Christopher", nazwisko="Nolan")
        o_spielberg = Osoba(imie="Steven", nazwisko="Spielberg")
        o_villeneuve = Osoba(imie="Denis", nazwisko="Villeneuve")
        o_dicaprio = Osoba(imie="Leonardo", nazwisko="DiCaprio")
        db.add_all([o_nolan, o_spielberg, o_villeneuve, o_dicaprio])
        db.flush()

        f_diuna = Film(
            tytul="Diuna: Część Druga",
            rok_premiery=2024,
            id_kategoria=kat_nowosc.id_kategoria,
        )
        f_incepcja = Film(
            tytul="Incepcja",
            rok_premiery=2010,
            id_kategoria=kat_standard.id_kategoria,
        )
        f_jurassic = Film(
            tytul="Park Jurajski",
            rok_premiery=1993,
            id_kategoria=kat_klasyka.id_kategoria,
        )
        db.add_all([f_diuna, f_incepcja, f_jurassic])
        db.flush()

        db.add_all(
            [
                FilmGatunek(id_film=f_diuna.id_film, id_gatunek=g_scifi.id_gatunek),
                FilmGatunek(
                    id_film=f_incepcja.id_film, id_gatunek=g_scifi.id_gatunek
                ),
                FilmGatunek(
                    id_film=f_incepcja.id_film, id_gatunek=g_akcja.id_gatunek
                ),
                FilmGatunek(
                    id_film=f_jurassic.id_film, id_gatunek=g_przygodowy.id_gatunek
                ),
                FilmOsoba(
                    id_film=f_diuna.id_film,
                    id_osoba=o_villeneuve.id_osoba,
                    rola="REŻYSER",
                ),
                FilmOsoba(
                    id_film=f_incepcja.id_film,
                    id_osoba=o_nolan.id_osoba,
                    rola="REŻYSER",
                ),
                FilmOsoba(
                    id_film=f_incepcja.id_film,
                    id_osoba=o_dicaprio.id_osoba,
                    rola="AKTOR",
                ),
                FilmOsoba(
                    id_film=f_jurassic.id_film,
                    id_osoba=o_spielberg.id_osoba,
                    rola="REŻYSER",
                ),
            ]
        )

        egz_1 = Egzemplarz(
            id_film=f_diuna.id_film,
            id_typ_nosnika=nosnik_bluray.id_typ_nosnika,
            kod_kreskowy="FR-BR-00112",
            status="DOSTEPNY",
        )
        egz_2 = Egzemplarz(
            id_film=f_diuna.id_film,
            id_typ_nosnika=nosnik_4k.id_typ_nosnika,
            kod_kreskowy="FR-4K-00113",
            status="DOSTEPNY",
        )
        egz_3 = Egzemplarz(
            id_film=f_incepcja.id_film,
            id_typ_nosnika=nosnik_4k.id_typ_nosnika,
            kod_kreskowy="FR-4K-00201",
            status="WYPOZYCZONY",
        )
        egz_4 = Egzemplarz(
            id_film=f_jurassic.id_film,
            id_typ_nosnika=nosnik_dvd.id_typ_nosnika,
            kod_kreskowy="FR-DVD-00301",
            status="USZKODZONY",
        )
        db.add_all([egz_1, egz_2, egz_3, egz_4])
        db.flush()

        k1 = Klient(
            imie="Jan",
            nazwisko="Kowalski",
            email="jan.kowalski@pwr.edu.pl",
            telefon="+48 501 202 303",
            limit_wypozyczen=5,
        )
        k2 = Klient(
            imie="Anna",
            nazwisko="Nowak",
            email="anna.nowak@pwr.edu.pl",
            telefon="+48 602 303 404",
            limit_wypozyczen=1,
        )
        db.add_all([k1, k2])
        db.flush()

        dzis = date.today()
        w1 = Wypozyczenie(
            id_egzemplarz=egz_1.id_egzemplarz,
            id_klient=k1.id_klient,
            data_wypozyczenia=dzis - timedelta(days=10),
            planowana_data=dzis - timedelta(days=7),
            data_zwrotu=dzis - timedelta(days=6),
            koszt_stawka=Decimal("54.00"),
        )
        w2 = Wypozyczenie(
            id_egzemplarz=egz_3.id_egzemplarz,
            id_klient=k2.id_klient,
            data_wypozyczenia=dzis - timedelta(days=7),
            planowana_data=dzis - timedelta(days=4),
            data_zwrotu=None,
            koszt_stawka=Decimal("48.00"),
        )
        db.add_all([w1, w2])
        db.flush()

        # Przykład opłaconej kary 1:1 dla historycznego zwrotu w1
        db.add(
            OplataKarna(
                id_wypozyczenie=w1.id_wypozyczenie,
                kwota=Decimal("27.00"),
                is_paid=True,
            )
        )

        db.commit()
        print("Baza danych FilmRent (11 tabel 3NF) zasilona pomyślnie!")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
