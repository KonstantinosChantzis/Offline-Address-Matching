"""Echte offene Adressdaten NRW (Gebäudereferenzen) laden und als Referenzverzeichnis speichern.

Quelle: Geobasis NRW, Gebäudereferenzen (ASCII), Lizenz dl-de/zero-2-0
Portal: https://www.opengeodata.nrw.de/produkte/geobasis/lk/akt/gebref_txt/
Formatbeschreibung: Bezirksregierung Köln, Datenformatbeschreibung Gebäudereferenzen

Ein Befehl (braucht Internet, ca. 90 MB Download für ganz NRW):
    python scripts/download_hauskoordinaten_nrw.py --gemeinde Essen

Ergebnis: data/referenz_adressen_nrw.csv (Spalten ref_id;strasse;hausnummer;plz;ort;x;y)
Danach:
    python scripts/02_adressabgleich.py --referenz data/referenz_adressen_nrw.csv --eingabe <eigene Liste>

Hinweis: Die Gebäudereferenzen enthalten keine Postleitzahl. Der Abgleich sucht dann
innerhalb der gewählten Gemeinde nur über Straße und Hausnummer.
"""

import argparse
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
ZIEL = REPO / "data" / "download"
URL = "https://www.opengeodata.nrw.de/produkte/geobasis/lk/akt/gebref_txt/gebref_EPSG25832_ASCII.zip"

# Spalten von gebref.txt laut Datenformatbeschreibung (21 Felder, Trennzeichen ";", UTF-8)
SPALTEN = [
    "nba", "oid", "qua", "landschl", "land", "regbezschl", "regbez", "kreisschl", "kreis",
    "gmdschl", "gmd", "ottschl", "ott", "strschl", "str", "hnr", "adz", "zone", "ostwert", "nordwert", "datum",
]


def laden(url):
    """ZIP herunterladen (falls noch nicht vorhanden) und entpacken; Pfad zu gebref.txt zurückgeben."""
    ZIEL.mkdir(parents=True, exist_ok=True)
    zip_pfad = ZIEL / Path(url).name
    if not zip_pfad.exists():
        print(f"Lade {url} ... (ca. 90 MB)")
        urllib.request.urlretrieve(url, zip_pfad)  # nosec B310 - feste https-Adresse des Landesportals
    with zipfile.ZipFile(zip_pfad) as z:
        z.extractall(ZIEL)
    treffer = sorted(ZIEL.rglob("gebref.txt"))
    if not treffer:
        raise SystemExit(f"gebref.txt nicht gefunden in {ZIEL}")
    return treffer[0]


def hat_kopfzeile(pfad):
    """Prüfen, ob die erste Zeile Spaltennamen enthält."""
    with open(pfad, encoding="utf-8") as f:
        return f.readline().lower().startswith("nba")


def umwandeln(gebref, gemeinde):
    """gebref.txt in Teilen lesen, nach Gemeinde filtern und im Referenzformat speichern."""
    teile = []
    for teil in pd.read_csv(gebref, sep=";", names=SPALTEN, header=0 if hat_kopfzeile(gebref) else None,
                            dtype=str, encoding="utf-8", chunksize=500_000):
        teil = teil[teil.gmd.str.strip().str.lower() == gemeinde.lower()]
        teile.append(teil)
    df = pd.concat(teile, ignore_index=True)
    if df.empty:
        raise SystemExit(f"Keine Adressen für Gemeinde '{gemeinde}' gefunden (Schreibweise wie in Spalte gmd).")
    df = df[df.hnr.fillna("0").str.strip() != "0"]
    aus = pd.DataFrame({
        "ref_id": range(1, len(df) + 1),
        "strasse": df.str.str.strip(),
        "hausnummer": df.hnr.str.strip() + df.adz.fillna("").str.strip(),
        "plz": "",
        "ort": df.gmd.str.strip(),
        "x": pd.to_numeric(df.ostwert.str.replace(",", "."), errors="coerce"),
        "y": pd.to_numeric(df.nordwert.str.replace(",", "."), errors="coerce"),
    }).dropna(subset=["x", "y"])
    ziel = REPO / "data" / "referenz_adressen_nrw.csv"
    aus.to_csv(ziel, sep=";", index=False, encoding="utf-8-sig")
    print(f"{len(aus)} Adressen ({gemeinde}) -> {ziel.relative_to(REPO)}")
    print(aus.head(5).to_string(index=False))


def main():
    ap = argparse.ArgumentParser(description="Gebäudereferenzen NRW laden und umwandeln")
    ap.add_argument("--gemeinde", default="Essen", help="Gemeindename wie in den Daten, z. B. Essen, Bottrop")
    ap.add_argument("--url", default=URL)
    args = ap.parse_args()
    umwandeln(laden(args.url), args.gemeinde)


if __name__ == "__main__":
    main()
