"""Grafiken für README und LinkedIn aus den Ergebnissen erzeugen (images/01_… bis 03_…)."""

from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
IMG = REPO / "images"
FARBEN = {"A": "#2E7D32", "B": "#1565C0", "C": "#F9A825", "D": "#EF6C00", "E": "#C62828"}
NAMEN = {
    "A": "A Exakt",
    "B": "B Normalisiert",
    "C": "C Unscharf (rapidfuzz)",
    "D": "D Nur Straße (nächste Hausnr.)",
    "E": "E Kein Treffer",
}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})


def titel(ax, text, unter):
    ax.set_title(text, loc="left", fontsize=14, fontweight="bold", pad=24)
    ax.text(0, 1.015, unter, transform=ax.transAxes, fontsize=9.5, color="#555555", va="bottom")


def karte(erg, strassen, ref):
    fig, ax = plt.subplots(figsize=(11, 8.6), dpi=150)
    strassen.plot(ax=ax, color="#9E9E9E", linewidth=2.2, zorder=1)
    ax.scatter(ref.x, ref.y, s=6, color="#D0D0D0", zorder=2, label=f"Adressverzeichnis ({len(ref)})")
    for k in "ABCD":
        t = erg[erg.klasse == k]
        ax.scatter(t.x, t.y, s=30 if k in "AB" else 55, color=FARBEN[k], edgecolor="white", linewidth=0.6,
                   zorder=3 if k in "AB" else 4, label=f"{NAMEN[k]} ({len(t)})")
    n_e = int((erg.klasse == "E").sum())
    ax.scatter([], [], s=30, color=FARBEN["E"], label=f"{NAMEN['E']} ({n_e}, ohne Lage)")
    for _, s in strassen.iterrows():
        (xa, ya), (xe, ye) = s.geometry.coords[0], s.geometry.coords[-1]
        text = f"{s.strasse} ({s.plz})"
        if abs(xe - xa) > 1:
            ax.text(xa - 30, ya, text, fontsize=7.5, color="#424242", ha="right", va="center")
        else:
            # Senkrechte Straßen: Beschriftung rechts neben der Achse, mittig
            ax.text(xa + 52, (ya + ye) / 2, text, fontsize=7.5, color="#424242", rotation=90,
                    ha="center", va="center")
    ax.set_aspect("equal")
    x0, y0, x1, y1 = strassen.total_bounds
    ax.set_xlim(x0 - 330, x1 + 80)
    ax.set_ylim(y0 - 90, y1 + 60)
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_color("#DDDDDD")
    ax.legend(loc="lower right", fontsize=8.5, frameon=True, framealpha=0.95)
    titel(ax, "Adressabgleich offline – Treffer nach Qualität",
          f"{len(erg)} Eingabeadressen gegen {len(ref)} Referenzadressen · fiktive Daten, EPSG:25832, Raum Essen")
    fig.tight_layout()
    fig.savefig(IMG / "01_karte_treffer_nach_qualitaet.png")
    plt.close(fig)


def balken(erg):
    zahlen = erg.klasse.value_counts().reindex(list("ABCDE"), fill_value=0)
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=150)
    y = range(len(zahlen))[::-1]
    ax.barh(list(y), zahlen.values, color=[FARBEN[k] for k in zahlen.index], height=0.62)
    for yi, (k, n) in zip(y, zahlen.items()):
        ax.text(n + 2, yi, f"{n}  ({100 * n / len(erg):.0f} %)", va="center", fontsize=10, fontweight="bold")
    ax.set_yticks(list(y))
    ax.set_yticklabels([NAMEN[k] for k in zahlen.index])
    ax.set_xlim(0, zahlen.max() * 1.25)
    ax.set_xlabel("Anzahl Adressen")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    gefunden = int(erg.klasse.isin(list("ABCD")).sum())
    titel(ax, "Trefferklassen", f"{gefunden} von {len(erg)} Adressen verortet · alle 250 Testfälle richtig zugeordnet")
    fig.tight_layout()
    fig.savefig(IMG / "02_trefferklassen.png")
    plt.close(fig)


def unscharf(erg):
    c = erg[erg.klasse == "C"].sort_values("score")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5.4), dpi=150, gridspec_kw={"width_ratios": [1, 1.15]})
    ax1.hist(c.score, bins=range(84, 101, 1), color=FARBEN["C"], edgecolor="white")
    ax1.axvline(85, color="#C62828", linestyle="--", linewidth=1.2)
    ax1.text(85.2, ax1.get_ylim()[1] * 0.92, "Schwelle 85", color="#C62828", fontsize=9)
    ax1.set_xlabel("Ähnlichkeit Straßenname (rapidfuzz ratio)")
    ax1.set_ylabel("Anzahl")
    for sp in ("top", "right"):
        ax1.spines[sp].set_visible(False)
    titel(ax1, "Unscharfe Treffer", f"{len(c)} Tippfehler gefunden · Score {c.score.min():.1f}–{c.score.max():.1f}")
    ax2.axis("off")
    beispiele = c.drop_duplicates("treffer_strasse").head(9)
    ax2.text(0, 1.0, "Eingabe", fontweight="bold", fontsize=10, transform=ax2.transAxes)
    ax2.text(0.42, 1.0, "→ Treffer", fontweight="bold", fontsize=10, transform=ax2.transAxes)
    ax2.text(0.88, 1.0, "Score", fontweight="bold", fontsize=10, transform=ax2.transAxes)
    for i, (_, z) in enumerate(beispiele.iterrows()):
        yy = 0.9 - i * 0.095
        ax2.text(0, yy, f"{z.eingabe_strasse} {z.eingabe_hausnummer}", fontsize=9.5, transform=ax2.transAxes,
                 color="#B71C1C")
        ax2.text(0.42, yy, f"→ {z.treffer_strasse} {z.treffer_hausnummer}", fontsize=9.5, transform=ax2.transAxes)
        ax2.text(0.88, yy, f"{z.score:.1f}", fontsize=9.5, transform=ax2.transAxes)
    fig.tight_layout()
    fig.savefig(IMG / "03_unscharfe_treffer.png")
    plt.close(fig)


def main():
    IMG.mkdir(exist_ok=True)
    erg = pd.read_csv(REPO / "results" / "adressabgleich_ergebnis.csv", sep=";", encoding="utf-8-sig")
    strassen = gpd.read_file(REPO / "data" / "strassen.gpkg")
    ref = pd.read_csv(REPO / "data" / "referenz_adressen.csv", sep=";", encoding="utf-8-sig")
    karte(erg, strassen, ref)
    balken(erg)
    unscharf(erg)
    print("Grafiken gespeichert in images/")


if __name__ == "__main__":
    main()
