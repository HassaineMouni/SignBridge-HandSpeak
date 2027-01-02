"""Produit les tableaux et graphiques du rapport à partir des CSV de mesures_final/.

Usage : python make_tables.py            (lit mesures_final/, écrit mesures_final/rapport/)
Aucun chiffre n'est saisi à la main : tout vient des CSV écrits par bench_final.py.
"""
import csv
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

SRC = sys.argv[1] if len(sys.argv) > 1 else "mesures_final"
OUT = os.path.join(SRC, "rapport")
NOMS = {"S1": "S1 Cloud", "S2": "S2 Fog", "S3": "S3 Edge (émulé)"}
COULEUR = {"S1": "#4C72B0", "S2": "#55A868", "S3": "#C44E52"}


def lire(nom):
    with open(os.path.join(SRC, nom), newline="", encoding="utf8") as f:
        return list(csv.DictReader(f))


def fr(v, d=1):
    return f"{v:.{d}f}".replace(".", ",")


def tableau(titre, entete, lignes):
    t = [f"**{titre}**", "", "| " + " | ".join(entete) + " |", "|" + "---|" * len(entete)]
    return "\n".join(t + ["| " + " | ".join(l) + " |" for l in lignes]) + "\n"


def main():
    os.makedirs(OUT, exist_ok=True)
    q, lat, octets = lire("qualite.csv"), lire("latence.csv"), lire("octets.csv")
    ctx = {l["cle"]: l["valeur"] for l in lire("contexte.csv")}
    blocs = []

    blocs.append(tableau("Qualité sur le vocabulaire (24 classes), sans seuil [M]",
                         ["Scénario", "Protocole", "Essais", "Exactitude (%)", "F1 macro"],
                         [[NOMS[l["scenario"]], l["protocole"], l["essais"], fr(float(l["exactitude_pct"]), 2),
                           fr(float(l["f1_macro"]), 3)] for l in q]))

    def stats(ms):
        return [fr(ms.mean()), fr(ms.std(ddof=1)), fr(np.median(ms)), fr(np.percentile(ms, 95)), fr(ms.max())]

    series, lignes, medianes = {}, [], {}
    for sc in ("S2", "S1"):
        tout = np.array([float(l["ms"]) for l in lat if l["scenario"] == sc])
        medianes[sc] = float(np.median(tout))
        for n in ("1", "2", "3"):
            ms = np.array([float(l["ms"]) for l in lat if l["scenario"] == sc and l["serie"] == n])
            series[(sc, n)] = ms
            lignes.append([NOMS[sc], n, str(len(ms))] + stats(ms))
        lignes.append([NOMS[sc], "**toutes**", str(len(tout))] + stats(tout))
    blocs.append(tableau("Temps de classification en ms, sans MediaPipe (S1 : aller-retour HTTP en local) [M]",
                         ["Scénario", "Série", "n", "Moyenne", "Écart-type", "Médiane", "p95", "Max"], lignes))

    if ctx["rtt_tcp_median_ms"] != "non mesuré":
        rtt = float(ctx["rtt_tcp_median_ms"])
        blocs.append(tableau(
            f"S1 avec un serveur distant : estimation [E] (RTT TCP médian {fr(rtt)} ms [M] vers {ctx['serveur_distant']})",
            ["Hypothèse", "Médiane estimée (ms)"],
            [["connexion réutilisée (1 aller-retour de plus)", fr(medianes["S1"] + rtt, 0)],
             ["nouvelle connexion par appel, cas de notre code (2 allers-retours)", fr(medianes["S1"] + 2 * rtt, 0)]]))

    o = {(l["scenario"], l["sens"]): float(l["octets"]) for l in octets}
    blocs.append(tableau("Octets par prédiction, corps JSON sans en-têtes HTTP [M]",
                         ["Scénario", "Envoyés", "Reçus"],
                         [[NOMS["S1"], fr(o[("S1", "envoyes")], 0), fr(o[("S1", "recus")], 0)],
                          [NOMS["S2"], "0", "0"]]))
    blocs.append(f"Machine : {ctx['machine']}. Date : {ctx['date']}.\n")
    with open(os.path.join(OUT, "tableaux.md"), "w", encoding="utf8") as f:
        f.write("\n".join(blocs))

    fig, ax = plt.subplots(figsize=(7, 4))
    cles = [(sc, n) for sc in ("S2", "S1") for n in ("1", "2", "3")]
    bp = ax.boxplot([series[c] for c in cles], showfliers=False, patch_artist=True, whis=(5, 95))
    for boite, (sc, _) in zip(bp["boxes"], cles):
        boite.set_facecolor(COULEUR[sc])
    ax.set_xticklabels([f"{sc}\nsérie {n}" for sc, n in cles])
    ax.set_ylabel("ms")
    ax.set_title("Temps de classification [M] (boîte : quartiles, moustaches : p5 à p95)", fontsize=10)
    ax.set_ylim(bottom=0)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "latence.png"), dpi=150)

    fig, ax = plt.subplots(figsize=(7, 4))
    protos = ["A", "B", "tous"]
    for i, sc in enumerate(("S1", "S2", "S3")):
        v = [float(next(l for l in q if l["scenario"] == sc and l["protocole"] == p)["exactitude_pct"]) for p in protos]
        barres = ax.bar(np.arange(3) + (i - 1) * 0.27, v, 0.27, label=NOMS[sc], color=COULEUR[sc])
        ax.bar_label(barres, [fr(x) for x in v], fontsize=8)
    ax.set_xticks(range(3), ["Protocole A", "Protocole B", "Tous"])
    ax.set_ylim(0, 110)
    ax.set_ylabel("exactitude top-1 (%)")
    ax.set_title("Exactitude sans seuil, 24 classes [M] (S1 et S2 : même modèle)", fontsize=10)
    ax.legend(fontsize=8, ncol=3, loc="upper center")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "qualite.png"), dpi=150)
    print("\n".join(blocs))


if __name__ == "__main__":
    main()
