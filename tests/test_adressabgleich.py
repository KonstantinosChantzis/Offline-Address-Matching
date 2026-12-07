"""Tests für Normalisierung und Abgleich (synthetische Daten)."""

import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
from address_matching import (  # noqa: E402
    Adressabgleich,
    normalisiere_plz,
    normalisiere_strasse,
    zerlege_hausnummer,
)

REF = [
    {"ref_id": 1, "strasse": "Friedrich-Ebert-Straße", "hausnummer": "14", "plz": "45128", "ort": "Essen",
     "x": 1.0, "y": 1.0},
    {"ref_id": 2, "strasse": "Friedrich-Ebert-Straße", "hausnummer": "18a", "plz": "45128", "ort": "Essen",
     "x": 2.0, "y": 2.0},
    {"ref_id": 3, "strasse": "Schulstraße", "hausnummer": "5", "plz": "45127", "ort": "Essen", "x": 3.0, "y": 3.0},
    {"ref_id": 4, "strasse": "Schulstraße", "hausnummer": "5", "plz": "45130", "ort": "Essen", "x": 4.0, "y": 4.0},
    {"ref_id": 5, "strasse": "Am Mühlenbach", "hausnummer": "7", "plz": "45127", "ort": "Essen", "x": 5.0, "y": 5.0},
    {"ref_id": 6, "strasse": "Am Mühlenbach", "hausnummer": "11", "plz": "45127", "ort": "Essen",
     "x": 6.0, "y": 6.0},
]


@pytest.mark.parametrize("text, erwartet", [
    ("Friedrich-Ebert-Str.", "friedrich ebertstrasse"),
    ("FRIEDRICH EBERT STRASSE", "friedrich ebertstrasse"),
    ("Schul Straße", "schulstrasse"),
    ("schulstr", "schulstrasse"),
    ("  Am  Muehlenbach ", "am muehlenbach"),
    ("Am Mühlenbach", "am muehlenbach"),
])
def test_normalisiere_strasse(text, erwartet):
    assert normalisiere_strasse(text) == erwartet


@pytest.mark.parametrize("text, erwartet", [
    ("12a", (12, "a")), ("12 A", (12, "a")), ("12-a", (12, "a")), ("7", (7, "")), ("", (None, "")),
])
def test_zerlege_hausnummer(text, erwartet):
    assert zerlege_hausnummer(text) == erwartet


def test_normalisiere_plz():
    assert normalisiere_plz("45127.0") == "45127"
    assert normalisiere_plz(" 45 127 ") == "45127"
    assert normalisiere_plz("4512") == ""


def test_stufen():
    a = Adressabgleich(REF)
    assert a.abgleichen("Friedrich-Ebert-Straße", "14", "45128")["klasse"] == "A"
    erg = a.abgleichen("Friedrich Ebert Str.", "18 A", "45128")
    assert (erg["klasse"], erg["ref_id"]) == ("B", 2)
    erg = a.abgleichen("Am Mühlenbch", "7", "45127")
    assert (erg["klasse"], erg["ref_id"]) == ("C", 5)
    assert 85 <= erg["score"] < 100
    erg = a.abgleichen("Am Mühlenbach", "9", "45127")
    assert erg["klasse"] == "D" and erg["ref_id"] in (5, 6)
    assert a.abgleichen("Im Winkel", "3", "45127")["klasse"] == "E"


def test_ohne_plz_eindeutig_und_mehrdeutig():
    a = Adressabgleich(REF)
    erg = a.abgleichen("Am Mühlenbach", "11", "")
    assert (erg["klasse"], erg["ref_id"]) == ("B", 6)
    # Schulstraße 5 gibt es in zwei PLZ -> kein Treffer, damit nichts falsch zugeordnet wird
    assert a.abgleichen("Schulstraße", "5", "")["klasse"] == "E"


def test_naechste_hausnummer_gleiche_seite():
    a = Adressabgleich(REF)
    erg = a.abgleichen("Am Mühlenbach", "13", "45127")
    assert erg["treffer_hausnummer"] == "11"


def test_gesamtlauf_mit_testdaten(tmp_path):
    """Kompletter Lauf: alle 250 bekannten Testfälle müssen richtig sein."""
    subprocess.run([sys.executable, str(REPO / "scripts" / "02_adressabgleich.py"), "--ausgabe", str(tmp_path)],
                   check=True, capture_output=True)
    erg = pd.read_csv(tmp_path / "adressabgleich_ergebnis.csv", sep=";", encoding="utf-8-sig")
    soll = pd.read_csv(REPO / "data" / "testfaelle_soll.csv", sep=";", encoding="utf-8-sig")
    m = erg.merge(soll, on="eingabe_id")
    assert len(m) == 250
    assert (m.klasse == m.soll_klasse).all()
    abc = m[m.soll_klasse.isin(["A", "B", "C"])]
    assert (abc.ref_id == abc.soll_ref_id).all()
    assert erg.klasse.value_counts().to_dict() == {"A": 120, "B": 60, "C": 40, "D": 15, "E": 15}
    assert (tmp_path / "adressabgleich_ergebnis.xlsx").exists()
    assert (tmp_path / "adressabgleich_ergebnis.gpkg").exists()


def test_verzeichnis_ohne_plz():
    """Gebäudereferenzen NRW haben keine PLZ: Abgleich nur über Straße und Hausnummer."""
    ref = [dict(r, plz="") for r in REF if r["ref_id"] in (1, 2, 5, 6)]
    a = Adressabgleich(ref)
    erg = a.abgleichen("Friedrich Ebert Str.", "14", "45128")
    assert (erg["klasse"], erg["ref_id"]) == ("B", 1)
    erg = a.abgleichen("Am Mühlenbch", "11", "45127")
    assert (erg["klasse"], erg["ref_id"]) == ("C", 6)


def test_gebref_umwandeln(tmp_path, monkeypatch):
    """Kleine fiktive gebref.txt im Format der Datenformatbeschreibung (21 Felder, ohne Kopfzeile)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("dl", REPO / "scripts" / "download_hauskoordinaten_nrw.py")
    dl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dl)
    zeilen = [
        "N;DENW00000000001;A;05;NRW;1;Düsseldorf;13;Essen;000;Essen;0001;Mitte;00001;Lindenallee;12;a;32;"
        "361500.123;5700500.456;2026-10-01",
        "N;DENW00000000002;A;05;NRW;1;Düsseldorf;13;Essen;000;Essen;0001;Mitte;00001;Lindenallee;0;;32;"
        "361510.000;5700510.000;2026-10-01",
        "N;DENW00000000003;A;05;NRW;1;Düsseldorf;62;Bottrop;000;Bottrop;0001;Mitte;00002;Hauptstraße;3;;32;"
        "360000.000;5710000.000;2026-10-01",
    ]
    gebref = tmp_path / "gebref.txt"
    gebref.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    monkeypatch.setattr(dl, "REPO", tmp_path)
    (tmp_path / "data").mkdir()
    dl.umwandeln(gebref, "Essen")
    df = pd.read_csv(tmp_path / "data" / "referenz_adressen_nrw.csv", sep=";", encoding="utf-8-sig", dtype=str)
    assert len(df) == 1
    assert (df.strasse[0], df.hausnummer[0], df.ort[0]) == ("Lindenallee", "12a", "Essen")
    assert float(df.x[0]) == 361500.123
