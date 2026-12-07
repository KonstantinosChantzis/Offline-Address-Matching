# Offline Address Matching

[English](#offline-address-matching) | [Deutsch](#deutsch)

Matching an address list against a local address register **without any internet geocoding service**: **Excel/CSV address list** → **exact match** → **normalised match** (abbreviations, umlauts, upper/lower case, house number suffixes) → **fuzzy match with rapidfuzz** (typos) → **street-level fallback** (nearest house number) → **points with match quality** as GeoPackage, CSV and Excel.

![Map of matched addresses by match quality](images/01_karte_treffer_nach_qualitaet.png)

---

## Key results

Test with synthetic data (fictitious, EPSG:25832, Essen area): **250 input addresses** against a register of **771 addresses on 15 streets in 3 postcodes**.

| Match class | Addresses | Share |
|---|---|---|
| **A – Exact** | 120 | 48 % |
| **B – Normalised** (e.g. "Friedrich Ebert Str.", "HAUPTSTRASSE", "18 A", no postcode but unique) | 60 | 24 % |
| **C – Fuzzy** (typos, rapidfuzz score 87.5–97.7, Ø 92.7) | 40 | 16 % |
| **D – Street only** (house number missing in register → nearest number on the same side) | 15 | 6 % |
| **E – No match** (street not in register) | 15 | 6 % |
| **Located in total** | **235 of 250** | **94 %** |
| **Checked against known test cases** | **250 of 250 correct** | 100 % |

**Interpretation:** 72 % of the addresses are found without any tolerance (A + B). The fuzzy stage adds another 16 % and the street-level stage another 6 %. Streets that do not exist in the register reach at most a similarity of 58.3 – far below the threshold of 85 – so no address is assigned to a wrong street. Ambiguous addresses without postcode (same street and number in two postcodes) are deliberately **not** matched. Runtime for 250 addresses: under 1 second.

![Match classes](images/02_trefferklassen.png)

![Fuzzy matches](images/03_unscharfe_treffer.png)

---

## Workflow

| Step | Content |
|---|---|
| 1. Test data | `scripts/01_testdaten_erzeugen.py` creates 15 streets, 771 register addresses (incl. suffixes like "18a") and 250 input addresses with known cases: exact, other spelling, missing postcode, typo, house number missing, unknown street |
| 2. Normalisation | lower case, ä→ae/ö→oe/ü→ue/ß→ss, "Str."/"strasse"/"Straße" → "strasse", hyphens and double spaces, house number "12 A" → "12a", postcode only 5 digits |
| 3. Matching | Stage A exact → stage B normalised key postcode\|street\|number (without postcode only if unique) → stage C rapidfuzz `ratio` on street names within the postcode (threshold 85, adjustable) → stage D nearest house number on the same street side → E no match |
| 4. Output | `results/adressabgleich_ergebnis.gpkg` (points), `.csv`, `.xlsx` with sheets Kennzahlen, Detail (coloured by class), Nicht gefunden, Prüfung Testfälle |
| 5. Charts | `scripts/03_grafiken.py` creates map, class chart and fuzzy examples |
| 6. Tests | `pytest` – 18 tests (normalisation, every stage, ambiguity, register without postcode, NRW import, full run with 250 known cases) |

## Limitations

- All data is **synthetic** (fictitious streets in the Essen area). Real address registers have more special cases (e.g. "Am Markt 1–3", house number ranges, historic street names).
- Stage D gives the position of the nearest existing house number, not an interpolated position.
- For real data: `python scripts/download_hauskoordinaten_nrw.py --gemeinde Essen` downloads the official NRW building references (Gebäudereferenzen, ~90 MB, licence dl-de/zero-2-0) and writes `data/referenz_adressen_nrw.csv`. This dataset has no postcode, so matching then uses street and house number within the chosen municipality.

---

## Repository structure

```
Offline-Address-Matching/
├── data/
│   ├── referenz_adressen.gpkg / .csv   # local address register (771 addresses, fictitious)
│   ├── strassen.gpkg                   # street axes for maps
│   ├── eingabe_adressen.xlsx / .csv    # address list to be matched (250)
│   └── testfaelle_soll.csv             # known expected results for checking
├── src/address_matching/
│   ├── normalisierung.py               # street, house number and postcode normalisation
│   └── abgleich.py                     # matching stages A–E
├── scripts/
│   ├── 01_testdaten_erzeugen.py        # create synthetic test data
│   ├── 02_adressabgleich.py            # run matching, write GeoPackage/CSV/Excel
│   ├── 03_grafiken.py                  # charts for README
│   └── download_hauskoordinaten_nrw.py # real open data NRW (run yourself)
├── results/                            # adressabgleich_ergebnis.gpkg / .csv / .xlsx
├── images/                             # 01_… to 03_… charts
├── tests/test_adressabgleich.py        # pytest
├── requirements.txt
├── LICENSE
└── README.md
```

## Run

```bash
pip install -r requirements.txt
python scripts/01_testdaten_erzeugen.py
python scripts/02_adressabgleich.py
python scripts/03_grafiken.py
pytest -q

# own list (columns eingabe_id, strasse, hausnummer, plz) and own register
python scripts/02_adressabgleich.py --eingabe my_list.xlsx --referenz data/referenz_adressen_nrw.csv --schwelle 88
```

## Tools

Python · pandas · GeoPandas · Shapely · rapidfuzz · openpyxl · Matplotlib · GeoPackage · pytest

## Data sources

- Synthetic test data, created with `scripts/01_testdaten_erzeugen.py` (fictitious streets and addresses, no personal data)
- For real use: Geobasis NRW, Gebäudereferenzen / house coordinates, [opengeodata.nrw.de](https://www.opengeodata.nrw.de/produkte/geobasis/lk/akt/gebref_txt/), licence dl-de/zero-2-0

## License

MIT License – see [LICENSE](LICENSE)

---
---

# Deutsch

Abgleich einer Adressliste mit einem lokalen Adressverzeichnis **ganz ohne Internet-Geocoding-Dienst**: **Adressliste aus Excel/CSV** → **exakter Abgleich** → **normalisierter Abgleich** (Abkürzungen, Umlaute, Groß-/Kleinschreibung, Hausnummernzusätze) → **unscharfer Abgleich mit rapidfuzz** (Tippfehler) → **Straßenebene** (nächste Hausnummer) → **Punkte mit Trefferqualität** als GeoPackage, CSV und Excel.

![Karte der Treffer nach Qualität](images/01_karte_treffer_nach_qualitaet.png)

---

## Wichtigste Ergebnisse

Test mit synthetischen Daten (fiktiv, EPSG:25832, Raum Essen): **250 Eingabeadressen** gegen ein Verzeichnis mit **771 Adressen auf 15 Straßen in 3 Postleitzahlen**.

| Trefferklasse | Adressen | Anteil |
|---|---|---|
| **A – Exakt** | 120 | 48 % |
| **B – Normalisiert** (z. B. „Friedrich Ebert Str.“, „HAUPTSTRASSE“, „18 A“, ohne PLZ aber eindeutig) | 60 | 24 % |
| **C – Unscharf** (Tippfehler, rapidfuzz-Score 87,5–97,7, Ø 92,7) | 40 | 16 % |
| **D – Nur Straße** (Hausnummer fehlt im Verzeichnis → nächste Nummer auf derselben Seite) | 15 | 6 % |
| **E – Kein Treffer** (Straße nicht im Verzeichnis) | 15 | 6 % |
| **Verortet gesamt** | **235 von 250** | **94 %** |
| **Geprüft gegen bekannte Testfälle** | **250 von 250 richtig** | 100 % |

**Interpretation:** 72 % der Adressen werden ohne Toleranz gefunden (A + B). Die unscharfe Stufe bringt weitere 16 %, die Straßenebene weitere 6 %. Straßen, die es im Verzeichnis nicht gibt, erreichen höchstens eine Ähnlichkeit von 58,3 – weit unter der Schwelle 85 – deshalb wird keine Adresse einer falschen Straße zugeordnet. Mehrdeutige Adressen ohne PLZ (gleiche Straße und Nummer in zwei PLZ) werden bewusst **nicht** zugeordnet. Laufzeit für 250 Adressen: unter 1 Sekunde.

![Trefferklassen](images/02_trefferklassen.png)

![Unscharfe Treffer](images/03_unscharfe_treffer.png)

---

## Ablauf

| Schritt | Inhalt |
|---|---|
| 1. Testdaten | `scripts/01_testdaten_erzeugen.py` erzeugt 15 Straßen, 771 Verzeichnisadressen (inkl. Zusätze wie „18a“) und 250 Eingabeadressen mit bekannten Fällen: exakt, andere Schreibweise, PLZ fehlt, Tippfehler, Hausnummer fehlt, unbekannte Straße |
| 2. Normalisierung | Kleinschreibung, ä→ae/ö→oe/ü→ue/ß→ss, „Str.“/„strasse“/„Straße“ → „strasse“, Bindestriche und doppelte Leerzeichen, Hausnummer „12 A“ → „12a“, PLZ nur 5 Ziffern |
| 3. Abgleich | Stufe A exakt → Stufe B normalisierter Schlüssel PLZ\|Straße\|Nummer (ohne PLZ nur wenn eindeutig) → Stufe C rapidfuzz `ratio` auf Straßennamen innerhalb der PLZ (Schwelle 85, einstellbar) → Stufe D nächste Hausnummer auf derselben Straßenseite → E kein Treffer |
| 4. Ausgabe | `results/adressabgleich_ergebnis.gpkg` (Punkte), `.csv`, `.xlsx` mit Blättern Kennzahlen, Detail (farbig nach Klasse), Nicht gefunden, Prüfung Testfälle |
| 5. Grafiken | `scripts/03_grafiken.py` erzeugt Karte, Klassendiagramm und Beispiele für unscharfe Treffer |
| 6. Tests | `pytest` – 18 Tests (Normalisierung, jede Stufe, Mehrdeutigkeit, Verzeichnis ohne PLZ, NRW-Import, Gesamtlauf mit 250 bekannten Fällen) |

## Grenzen

- Alle Daten sind **synthetisch** (fiktive Straßen im Raum Essen). Echte Adressverzeichnisse haben mehr Sonderfälle (z. B. „Am Markt 1–3“, Hausnummernbereiche, alte Straßennamen).
- Stufe D liefert die Lage der nächsten vorhandenen Hausnummer, keine interpolierte Lage.
- Für echte Daten: `python scripts/download_hauskoordinaten_nrw.py --gemeinde Essen` lädt die amtlichen Gebäudereferenzen NRW (ca. 90 MB, Lizenz dl-de/zero-2-0) und schreibt `data/referenz_adressen_nrw.csv`. Diese Daten haben keine PLZ, deshalb sucht der Abgleich dann über Straße und Hausnummer innerhalb der gewählten Gemeinde.

## Ausführen

```bash
pip install -r requirements.txt
python scripts/01_testdaten_erzeugen.py
python scripts/02_adressabgleich.py
python scripts/03_grafiken.py
pytest -q

# eigene Liste (Spalten eingabe_id, strasse, hausnummer, plz) und eigenes Verzeichnis
python scripts/02_adressabgleich.py --eingabe meine_liste.xlsx --referenz data/referenz_adressen_nrw.csv --schwelle 88
```

## Werkzeuge

Python · pandas · GeoPandas · Shapely · rapidfuzz · openpyxl · Matplotlib · GeoPackage · pytest

## Datenquellen

- Synthetische Testdaten, erzeugt mit `scripts/01_testdaten_erzeugen.py` (fiktive Straßen und Adressen, keine Personendaten)
- Für den echten Einsatz: Geobasis NRW, Gebäudereferenzen / Hauskoordinaten, [opengeodata.nrw.de](https://www.opengeodata.nrw.de/produkte/geobasis/lk/akt/gebref_txt/), Lizenz dl-de/zero-2-0

## Lizenz

MIT-Lizenz – siehe [LICENSE](LICENSE)
