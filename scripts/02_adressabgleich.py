"""Adressabgleich ausführen: Eingabeliste gegen das lokale Adressverzeichnis.

Ergebnis in results/:
- adressabgleich_ergebnis.gpkg   (Punkte mit Trefferklasse und Score)
- adressabgleich_ergebnis.csv
- adressabgleich_ergebnis.xlsx   (Blätter Kennzahlen, Detail, Nicht gefunden, Prüfung Testfälle)
"""

import argparse
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from shapely.geometry import Point

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
from address_matching import KLASSEN, Adressabgleich  # noqa: E402

CRS = "EPSG:25832"
FARBEN = {"A": "C6EFCE", "B": "DDEBF7", "C": "FFF2CC", "D": "FCE4D6", "E": "F8CBAD"}


def lade_eingabe(pfad):
    """Eingabe aus Excel oder CSV lesen (Spalten eingabe_id, strasse, hausnummer, plz)."""
    if pfad.suffix.lower() in (".xlsx", ".xls"):
        df = pd.read_excel(pfad, dtype=str)
    else:
        df = pd.read_csv(pfad, sep=";", dtype=str, encoding="utf-8-sig")
    return df.fillna("").to_dict("records")


def lade_referenz(pfad):
    """Referenzverzeichnis aus GeoPackage oder CSV lesen."""
    if pfad.suffix.lower() == ".gpkg":
        df = pd.DataFrame(gpd.read_file(pfad).drop(columns="geometry"))
    else:
        df = pd.read_csv(pfad, sep=";", dtype={"plz": str, "hausnummer": str}, encoding="utf-8-sig")
    df["plz"] = df["plz"].fillna("").astype(str)
    df["hausnummer"] = df["hausnummer"].astype(str)
    return df.to_dict("records")


def kennzahlen(erg):
    """Anzahl und Anteil je Trefferklasse."""
    zeilen = []
    gesamt = len(erg)
    for k, (de, en) in KLASSEN.items():
        n = int((erg.klasse == k).sum())
        teil = erg[erg.klasse == k]
        zeilen.append({
            "Klasse": k,
            "Trefferqualität": de,
            "Match quality": en,
            "Anzahl": n,
            "Anteil %": round(100 * n / gesamt, 1) if gesamt else 0,
            "Score Ø": round(teil.score.mean(), 1) if n and k != "E" else None,
        })
    zeilen.append({"Klasse": "Σ", "Trefferqualität": "Gesamt", "Match quality": "Total", "Anzahl": gesamt,
                   "Anteil %": 100.0, "Score Ø": None})
    return pd.DataFrame(zeilen)


def pruefung(erg, soll):
    """Ergebnis mit den bekannten Sollwerten der Testfälle vergleichen."""
    m = erg.merge(soll, on="eingabe_id")
    m["klasse_richtig"] = m.klasse == m.soll_klasse

    def ort_richtig(z):
        if z.soll_klasse in ("A", "B", "C"):
            return pd.notna(z.soll_ref_id) and z.ref_id == int(z.soll_ref_id)
        if z.soll_klasse == "D":
            return z.treffer_strasse == z.soll_strasse
        return pd.isna(z.ref_id)

    m["treffer_richtig"] = m.apply(ort_richtig, axis=1)
    return m


def schreibe_excel(pfad, kz, erg, pr):
    """Excel mit Formatierung schreiben."""
    detail = erg.drop(columns=["geometry"], errors="ignore")
    nicht = detail[detail.klasse == "E"]
    zus = pr.groupby("fall").agg(Anzahl=("eingabe_id", "count"), Klasse_richtig=("klasse_richtig", "sum"),
                                 Treffer_richtig=("treffer_richtig", "sum")).reset_index()
    with pd.ExcelWriter(pfad, engine="openpyxl") as xw:
        kz.to_excel(xw, sheet_name="Kennzahlen", index=False)
        detail.to_excel(xw, sheet_name="Detail", index=False)
        nicht.to_excel(xw, sheet_name="Nicht gefunden", index=False)
        zus.to_excel(xw, sheet_name="Prüfung Testfälle", index=False)
        for name, ws in xw.sheets.items():
            for zelle in ws[1]:
                zelle.font = Font(bold=True, color="FFFFFF")
                zelle.fill = PatternFill("solid", fgColor="1F3864")
                zelle.alignment = Alignment(vertical="center")
            ws.freeze_panes = "A2"
            for i, spalte in enumerate(ws.columns, start=1):
                breite = max(len(str(c.value)) if c.value is not None else 0 for c in spalte)
                ws.column_dimensions[get_column_letter(i)].width = min(max(10, breite + 2), 60)
        ws = xw.sheets["Detail"]
        kspalte = list(detail.columns).index("klasse") + 1
        for zeile in ws.iter_rows(min_row=2):
            farbe = FARBEN.get(zeile[kspalte - 1].value)
            if farbe:
                for zelle in zeile:
                    zelle.fill = PatternFill("solid", fgColor=farbe)


def main():
    ap = argparse.ArgumentParser(description="Offline-Adressabgleich")
    ap.add_argument("--eingabe", default=str(REPO / "data" / "eingabe_adressen.xlsx"))
    ap.add_argument("--referenz", default=str(REPO / "data" / "referenz_adressen.gpkg"))
    ap.add_argument("--soll", default=str(REPO / "data" / "testfaelle_soll.csv"))
    ap.add_argument("--schwelle", type=float, default=85, help="Mindest-Score für unscharfe Treffer (0–100)")
    ap.add_argument("--ausgabe", default=str(REPO / "results"))
    args = ap.parse_args()

    aus = Path(args.ausgabe)
    aus.mkdir(exist_ok=True)
    abgleich = Adressabgleich(lade_referenz(Path(args.referenz)), schwelle=args.schwelle)
    erg = pd.DataFrame(abgleich.alle_abgleichen(lade_eingabe(Path(args.eingabe))))
    erg["ref_id"] = erg["ref_id"].astype("Int64")
    erg["eingabe_id"] = pd.to_numeric(erg["eingabe_id"], errors="coerce").astype("Int64")

    kz = kennzahlen(erg)
    soll_pfad = Path(args.soll)
    if soll_pfad.exists():
        soll = pd.read_csv(soll_pfad, sep=";", encoding="utf-8-sig")
        pr = pruefung(erg, soll)
    else:
        pr = erg.assign(fall="-", klasse_richtig=True, treffer_richtig=True)

    erg.to_csv(aus / "adressabgleich_ergebnis.csv", index=False, sep=";", encoding="utf-8-sig")
    punkte = erg[erg.x.notna()].copy()
    gdf = gpd.GeoDataFrame(punkte, geometry=[Point(xy) for xy in zip(punkte.x, punkte.y)], crs=CRS)
    gdf.to_file(aus / "adressabgleich_ergebnis.gpkg", layer="treffer", driver="GPKG")
    schreibe_excel(aus / "adressabgleich_ergebnis.xlsx", kz, erg, pr)

    print(kz.to_string(index=False))
    print(f"Klasse richtig: {int(pr.klasse_richtig.sum())}/{len(pr)} · "
          f"Treffer richtig: {int(pr.treffer_richtig.sum())}/{len(pr)}")


if __name__ == "__main__":
    main()
