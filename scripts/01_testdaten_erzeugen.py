"""Synthetische Testdaten erzeugen (fiktiv, EPSG:25832, Raum Essen).

Ergebnis:
- data/referenz_adressen.gpkg / .csv  (lokales Adressverzeichnis mit Koordinaten)
- data/strassen.gpkg                   (Straßenachsen, nur für Karten)
- data/eingabe_adressen.xlsx / .csv    (Adressliste, die abgeglichen werden soll)
- data/testfaelle_soll.csv             (bekannte Sollwerte für die Prüfung)
"""

import math
import random
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString, Point

REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "data"
CRS = "EPSG:25832"
random.seed(42)

# Fiktive Straßen: (Name, PLZ, Startpunkt-Versatz in m, Richtung in Grad, Länge in m)
X0, Y0 = 361200.0, 5700400.0
STRASSEN = [
    ("Bahnhofstraße", "45127", (0, 0), 0, 620),
    ("Lindenallee", "45127", (0, 160), 0, 560),
    ("Kirchweg", "45127", (40, 320), 0, 420),
    ("Am Mühlenbach", "45127", (720, -40), 90, 520),
    ("Schulstraße", "45127", (860, -40), 90, 380),
    ("Gartenstraße", "45128", (0, 760), 0, 600),
    ("Rosenweg", "45128", (0, 920), 0, 380),
    ("Friedrich-Ebert-Straße", "45128", (0, 1080), 0, 640),
    ("Ringstraße", "45128", (720, 700), 90, 560),
    ("Schulstraße", "45130", (1100, 1400), 0, 460),
    ("Bergstraße", "45130", (1100, 1560), 0, 560),
    ("Hauptstraße", "45130", (1100, 1720), 0, 700),
    ("Zur Alten Zeche", "45130", (1960, 1300), 90, 520),
    ("Kastanienweg", "45130", (2120, 1300), 90, 440),
    ("Wiesenstraße", "45130", (1100, 1880), 0, 480),
]

ABSTAND = 22.0      # Abstand der Hausnummern entlang der Straße (m)
VERSATZ = 14.0      # Abstand der Gebäude zur Straßenachse (m)

UNBEKANNTE_STRASSEN = [
    "Im Winkel", "Talsperrenweg", "Uhlandplatz", "Am Kanal", "Möwenstieg",
    "Pfarrer-Kneipp-Ring", "Ostpark", "Hügelpfad", "Zum Sportplatz", "Fasanenhof",
    "Erlenbruch", "Heideblick", "Burgtor", "Am Wasserturm", "Quellenhang",
]


def strassen_und_adressen():
    """Straßenachsen und Adresspunkte (ungerade links, gerade rechts) erzeugen."""
    linien, adressen = [], []
    ref_id = 1
    for name, plz, (dx, dy), richtung, laenge in STRASSEN:
        rad = math.radians(richtung)
        ux, uy = math.cos(rad), math.sin(rad)
        nx, ny = -uy, ux
        x1, y1 = X0 + dx, Y0 + dy
        linien.append({"strasse": name, "plz": plz,
                       "geometry": LineString([(x1, y1), (x1 + ux * laenge, y1 + uy * laenge)])})
        anzahl = int(laenge // ABSTAND)
        for i in range(anzahl):
            d = 12 + i * ABSTAND
            for seite, nummer in ((1, 2 * i + 1), (-1, 2 * i + 2)):
                x = x1 + ux * d + nx * VERSATZ * seite + random.uniform(-2, 2)
                y = y1 + uy * d + ny * VERSATZ * seite + random.uniform(-2, 2)
                adressen.append({"ref_id": ref_id, "strasse": name, "hausnummer": str(nummer),
                                 "plz": plz, "ort": "Essen", "x": round(x, 2), "y": round(y, 2)})
                ref_id += 1
                # Jede 9. Nummer bekommt zusätzlich ein Gebäude mit Zusatz "a"
                if nummer % 9 == 0:
                    adressen.append({"ref_id": ref_id, "strasse": name, "hausnummer": f"{nummer}a",
                                     "plz": plz, "ort": "Essen",
                                     "x": round(x + ux * 8, 2), "y": round(y + uy * 8, 2)})
                    ref_id += 1
    return linien, adressen


def formatvariante(adr, k):
    """Gleiche Adresse, andere Schreibweise (wird durch Normalisierung gefunden)."""
    s, h, p = adr["strasse"], adr["hausnummer"], adr["plz"]
    art = k % 8
    if art == 0 and s.endswith("straße"):
        s = s[:-6] + "str."
    elif art == 1 and "straße" in s:
        s = s.replace("straße", "strasse")
    elif art == 2:
        s = s.upper()
    elif art == 3:
        s = s.lower()
    elif art == 4:
        s = s.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
        if s == adr["strasse"]:
            s = "  " + s.replace(" ", "  ") + " "
    elif art == 5:
        s = s.replace("-", " ").replace("straße", "Str.") if "-" in s else " " + s + "  "
    elif art == 6:
        h = h.upper() + " " if h[-1].isalpha() else h + " "
        s = s.replace(" ", "  ")
    else:
        s = s.replace("straße", " Straße") if s.endswith("straße") else s.upper()
    # Nur Leerzeichen am Rand reichen nicht: dann zusätzlich Kleinschreibung
    if (s.strip(), h.strip()) == (adr["strasse"], adr["hausnummer"]):
        s = s.lower()
    return s, h, p


def tippfehler(name, k):
    """Ein Tippfehler im Straßennamen (fehlender, vertauschter oder falscher Buchstabe)."""
    buchstaben = [i for i, c in enumerate(name) if c.isalpha() and i > 0]
    i = buchstaben[(k * 7) % len(buchstaben)]
    art = k % 3
    if art == 0:
        return name[:i] + name[i + 1:]
    if art == 1 and i + 1 < len(name) and name[i + 1].isalpha() and name[i] != name[i + 1]:
        return name[:i] + name[i + 1] + name[i] + name[i + 2:]
    ersatz = "e" if name[i] != "e" else "a"
    return name[:i] + ersatz + name[i + 1:]


def main():
    DATA.mkdir(exist_ok=True)
    linien, adressen = strassen_und_adressen()
    ref = pd.DataFrame(adressen)
    gdf_ref = gpd.GeoDataFrame(ref, geometry=[Point(xy) for xy in zip(ref.x, ref.y)], crs=CRS)
    gdf_ref.to_file(DATA / "referenz_adressen.gpkg", layer="referenz_adressen", driver="GPKG")
    ref.to_csv(DATA / "referenz_adressen.csv", index=False, encoding="utf-8-sig", sep=";")
    gpd.GeoDataFrame(linien, crs=CRS).to_file(DATA / "strassen.gpkg", layer="strassen", driver="GPKG")

    # Eingabeliste mit bekannten Fällen
    stichprobe = ref.sample(n=235, random_state=7).to_dict("records")
    eingabe, soll = [], []

    def neu(strasse, hausnummer, plz, fall, ref_id=None, soll_strasse=""):
        eid = len(eingabe) + 1
        eingabe.append({"eingabe_id": eid, "strasse": strasse, "hausnummer": hausnummer, "plz": plz})
        soll.append({"eingabe_id": eid, "fall": fall, "soll_ref_id": ref_id, "soll_strasse": soll_strasse,
                     "soll_klasse": {"exakt": "A", "format": "B", "ohne_plz": "B", "tippfehler": "C",
                                     "hausnummer_fehlt": "D", "unbekannt": "E"}[fall]})

    for a in stichprobe[:120]:
        neu(a["strasse"], a["hausnummer"], a["plz"], "exakt", a["ref_id"])
    for k, a in enumerate(stichprobe[120:175]):
        s, h, p = formatvariante(a, k)
        neu(s, h, p, "format", a["ref_id"])
    # 5 Adressen ohne PLZ (Straße nur in einer PLZ vorhanden)
    eindeutig = [a for a in stichprobe[175:195] if a["strasse"] != "Schulstraße"][:5]
    for a in eindeutig:
        neu(a["strasse"], a["hausnummer"], "", "ohne_plz", a["ref_id"])
    for k, a in enumerate(stichprobe[195:235]):
        neu(tippfehler(a["strasse"], k), a["hausnummer"], a["plz"], "tippfehler", a["ref_id"])
    # Hausnummer gibt es im Verzeichnis nicht (z. B. Neubau)
    for k in range(15):
        name, plz = STRASSEN[k][0], STRASSEN[k][1]
        maximal = ref[(ref.strasse == name) & (ref.plz == plz)].hausnummer.str.extract(r"(\d+)")[0].astype(int).max()
        neu(name, str(maximal + 2 + 2 * (k % 3)), plz, "hausnummer_fehlt", None, name)
    # Straßen, die es im Verzeichnis nicht gibt
    for k, name in enumerate(UNBEKANNTE_STRASSEN):
        neu(name, str(3 + k), STRASSEN[k][1], "unbekannt")

    df_e = pd.DataFrame(eingabe)
    df_e.to_csv(DATA / "eingabe_adressen.csv", index=False, encoding="utf-8-sig", sep=";")
    df_e.to_excel(DATA / "eingabe_adressen.xlsx", index=False, sheet_name="Adressen")
    pd.DataFrame(soll).to_csv(DATA / "testfaelle_soll.csv", index=False, encoding="utf-8-sig", sep=";")
    print(f"Referenz: {len(ref)} Adressen auf {len(linien)} Straßen")
    print(f"Eingabe: {len(df_e)} Adressen")
    print(pd.DataFrame(soll).fall.value_counts().to_string())


if __name__ == "__main__":
    main()
