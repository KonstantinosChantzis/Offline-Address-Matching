"""Mehrstufiger Adressabgleich gegen ein lokales Adressverzeichnis (ohne Internet)."""

from rapidfuzz import fuzz, process

from .normalisierung import (
    hausnummer_text,
    normalisiere_plz,
    normalisiere_strasse,
    zerlege_hausnummer,
)

# Trefferklassen: Kürzel -> (Deutsch, Englisch)
KLASSEN = {
    "A": ("Exakt", "Exact"),
    "B": ("Normalisiert", "Normalised"),
    "C": ("Unscharf", "Fuzzy"),
    "D": ("Nur Straße (nächste Hausnummer)", "Street only (nearest house number)"),
    "E": ("Kein Treffer", "No match"),
}


class Adressabgleich:
    """Abgleich in vier Stufen: exakt → normalisiert → unscharf → Straßenebene."""

    def __init__(self, referenz, schwelle=85):
        # referenz: Liste von dicts mit ref_id, strasse, hausnummer, plz, ort, x, y
        self.schwelle = schwelle
        self.referenz = list(referenz)
        self._exakt = {}
        self._norm = {}
        self._norm_ohne_plz = {}
        self._strassen_je_plz = {}
        self._nummern_je_strasse = {}
        for idx, r in enumerate(self.referenz):
            roh = self._roh_schluessel(r["plz"], r["strasse"], r["hausnummer"])
            self._exakt[roh] = idx
            plz = normalisiere_plz(r["plz"])
            strasse = normalisiere_strasse(r["strasse"])
            nummer, zusatz = zerlege_hausnummer(r["hausnummer"])
            hnr = hausnummer_text(nummer, zusatz)
            self._norm[f"{plz}|{strasse}|{hnr}"] = idx
            self._norm_ohne_plz.setdefault(f"{strasse}|{hnr}", []).append(idx)
            self._strassen_je_plz.setdefault(plz, set()).add(strasse)
            self._nummern_je_strasse.setdefault((plz, strasse), []).append((nummer, zusatz, idx))

    @staticmethod
    def _roh_schluessel(plz, strasse, hausnummer):
        # Exakter Vergleich: nur Leerzeichen am Rand entfernen
        return f"{str(plz).strip()}|{str(strasse).strip()}|{str(hausnummer).strip()}"

    def _ergebnis(self, klasse, idx=None, score=0.0, hinweis=""):
        de, en = KLASSEN[klasse]
        erg = {
            "klasse": klasse,
            "klasse_de": de,
            "klasse_en": en,
            "score": round(float(score), 1),
            "ref_id": None,
            "treffer_strasse": "",
            "treffer_hausnummer": "",
            "treffer_plz": "",
            "x": None,
            "y": None,
            "hinweis": hinweis,
        }
        if idx is not None:
            r = self.referenz[idx]
            erg.update(
                ref_id=r["ref_id"],
                treffer_strasse=r["strasse"],
                treffer_hausnummer=str(r["hausnummer"]),
                treffer_plz=str(r["plz"]),
                x=r["x"],
                y=r["y"],
            )
        return erg

    def _naechste_hausnummer(self, plz, strasse, nummer):
        """Nächste vorhandene Hausnummer, bevorzugt gleiche Straßenseite (gerade/ungerade)."""
        kandidaten = self._nummern_je_strasse.get((plz, strasse), [])
        if not kandidaten:
            return None
        if nummer is None:
            return kandidaten[0][2]
        gleiche_seite = [k for k in kandidaten if k[0] % 2 == nummer % 2]
        auswahl = gleiche_seite or kandidaten
        return min(auswahl, key=lambda k: (abs(k[0] - nummer), k[1]))[2]

    def _strasse_finden(self, plz, strasse):
        """Straße in der PLZ (oder überall, wenn PLZ fehlt) suchen: exakt oder unscharf."""
        if plz:
            bereiche = [plz] if plz in self._strassen_je_plz else []
        else:
            bereiche = list(self._strassen_je_plz)
        bester = None
        for p in bereiche:
            namen = self._strassen_je_plz[p]
            if strasse in namen:
                return p, strasse, 100.0
            treffer = process.extractOne(strasse, namen, scorer=fuzz.ratio, score_cutoff=self.schwelle)
            if treffer and (bester is None or treffer[1] > bester[2]):
                bester = (p, treffer[0], treffer[1])
        return bester

    def abgleichen(self, strasse, hausnummer, plz):
        """Eine Adresse abgleichen und das Ergebnis als dict zurückgeben."""
        # Stufe 1: exakt
        roh = self._roh_schluessel(plz, strasse, hausnummer)
        if roh in self._exakt:
            return self._ergebnis("A", self._exakt[roh], 100)

        p = normalisiere_plz(plz)
        # Verzeichnis ohne PLZ (z. B. Gebäudereferenzen NRW): PLZ der Eingabe nicht verwenden
        if p and p not in self._strassen_je_plz and set(self._strassen_je_plz) == {""}:
            p = ""
        s = normalisiere_strasse(strasse)
        nummer, zusatz = zerlege_hausnummer(hausnummer)
        hnr = hausnummer_text(nummer, zusatz)
        if not s:
            return self._ergebnis("E", hinweis="Straße fehlt · street missing")

        # Stufe 2: normalisiert (mit PLZ oder, wenn PLZ fehlt, nur wenn eindeutig)
        if p and f"{p}|{s}|{hnr}" in self._norm:
            return self._ergebnis("B", self._norm[f"{p}|{s}|{hnr}"], 100)
        if not p:
            liste = self._norm_ohne_plz.get(f"{s}|{hnr}", [])
            if len(liste) == 1:
                return self._ergebnis("B", liste[0], 100, "ohne PLZ, eindeutig · no postcode, unique")
            if len(liste) > 1:
                return self._ergebnis("E", hinweis="mehrdeutig ohne PLZ · ambiguous without postcode")

        # Stufe 3: unscharf über den Straßennamen
        gefunden = self._strasse_finden(p, s)
        if gefunden is None:
            return self._ergebnis("E", hinweis="Straße nicht gefunden · street not found")
        p2, s2, score = gefunden
        idx = self._norm.get(f"{p2}|{s2}|{hnr}")
        if idx is not None and score < 100:
            return self._ergebnis("C", idx, score)

        # Stufe 4: Straße gefunden, Hausnummer fehlt im Verzeichnis
        idx = self._naechste_hausnummer(p2, s2, nummer)
        r = self.referenz[idx]
        hinweis = (f"Hausnummer {hnr or '-'} fehlt, nächste {r['hausnummer']} · "
                   f"house number missing, nearest {r['hausnummer']}")
        return self._ergebnis("D", idx, score, hinweis)

    def alle_abgleichen(self, eingabe):
        """Liste von dicts (eingabe_id, strasse, hausnummer, plz) abgleichen."""
        ergebnisse = []
        for e in eingabe:
            erg = self.abgleichen(e["strasse"], e["hausnummer"], e["plz"])
            zeile = {
                "eingabe_id": e["eingabe_id"],
                "eingabe_strasse": e["strasse"],
                "eingabe_hausnummer": e["hausnummer"],
                "eingabe_plz": e["plz"],
            }
            zeile.update(erg)
            ergebnisse.append(zeile)
        return ergebnisse
