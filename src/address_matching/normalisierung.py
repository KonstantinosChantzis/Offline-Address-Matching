"""Normalisierung von Straßennamen, Hausnummern und Postleitzahlen."""

import re

# Ersetzungen für Umlaute und ß (nur für den Vergleichsschlüssel)
_UMLAUTE = {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}

# Typische Abkürzungen am Ende oder im Namen
_ABKUERZUNGEN = [
    (r"str\.?$", "strasse"),
    (r"\bstr\.?\b", "strasse"),
    (r"strase$", "strasse"),
    (r"\bpl\.?$", "platz"),
    (r"\bweg\.?$", "weg"),
]


def normalisiere_strasse(text):
    """Straßenname in einen einheitlichen Vergleichsschlüssel umwandeln.

    Beispiel: "Friedrich-Ebert-Str." -> "friedrich ebertstrasse"
    """
    if text is None:
        return ""
    s = str(text).strip().lower()
    for alt, neu in _UMLAUTE.items():
        s = s.replace(alt, neu)
    # Bindestriche, Punkte und Kommas als Trenner behandeln (Punkt bei "str." zuerst auflösen)
    s = re.sub(r"str\.", "str ", s)
    s = re.sub(r"[-,/]", " ", s)
    s = s.replace(".", " ")
    s = re.sub(r"\s+", " ", s).strip()
    for muster, ersatz in _ABKUERZUNGEN:
        s = re.sub(muster, ersatz, s)
    # "lindenstrasse" und "linden strasse" gleich behandeln
    s = re.sub(r"(\w) strasse$", r"\1strasse", s)
    s = re.sub(r"(\w) weg$", r"\1weg", s)
    return s


def zerlege_hausnummer(text):
    """Hausnummer in Zahl und Zusatz zerlegen.

    "12a", "12 A", "12-a" -> (12, "a"); "7" -> (7, ""); ungültig -> (None, "")
    """
    if text is None:
        return None, ""
    s = str(text).strip().lower()
    treffer = re.match(r"^(\d+)\s*[-/]?\s*([a-z]?)\b", s)
    if not treffer:
        return None, ""
    return int(treffer.group(1)), treffer.group(2)


def hausnummer_text(nummer, zusatz):
    """Hausnummer wieder als Text, z. B. (12, "a") -> "12a"."""
    if nummer is None:
        return ""
    return f"{nummer}{zusatz}"


def normalisiere_plz(text):
    """Nur die Ziffern der Postleitzahl behalten (5 Stellen), sonst leer."""
    if text is None:
        return ""
    s = str(text).strip()
    # Zahl aus Excel kann als "45127.0" ankommen
    if re.fullmatch(r"\d+\.0", s):
        s = s[:-2]
    ziffern = re.sub(r"\D", "", s)
    return ziffern if len(ziffern) == 5 else ""


def schluessel(plz, strasse, hausnummer):
    """Normalisierter Schlüssel PLZ|Straße|Hausnummer."""
    nummer, zusatz = zerlege_hausnummer(hausnummer)
    return f"{normalisiere_plz(plz)}|{normalisiere_strasse(strasse)}|{hausnummer_text(nummer, zusatz)}"
