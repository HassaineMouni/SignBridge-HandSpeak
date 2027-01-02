"""Tâche 3 : effet de la règle de masse sur les signes hors vocabulaire.

Usage : python mesure_rejet.py MODELE.joblib testset_hv.csv testset_webcam.csv
Un essai hors vocabulaire donne un FAUX MESSAGE si masse >= MIN_MASS et confiance >= 0,40.
Mesure essai par essai (une image) : la vision en direct exige en plus 4 images identiques de suite.
Écrit mesures_hv/rejet.csv et mesures_hv/rejet_par_signe.csv.
"""
import argparse
import csv
import os

import joblib
import numpy as np

VOCAB = set("013457" "89" "bcdfghiklpruvwxy")   # 24 classes, comme la vision et l'API
SEUIL = 0.40
MASSES = [0.0, 0.02, 0.05, 0.10, 0.15, 0.20]


def lire(path):
    with open(path, newline="", encoding="utf8") as f:
        r = list(csv.DictReader(f))
    X = np.array([[float(x[f"f{i}"]) for i in range(82)] for x in r], dtype="float32")
    return X, np.array([x["classe"] for x in r]), np.array([x["signer_id"] for x in r])


def predire(b, X):
    P = b["model"].predict_proba(X)
    noms = np.array([str(c) for c in b["label_encoder"].inverse_transform(b["model"].classes_)])
    idx = np.array([n in VOCAB for n in noms])
    Q = np.where(idx, P, 0.0)
    masse = Q.sum(axis=1)
    conf = Q.max(axis=1) / np.where(masse > 0, masse, 1)
    return noms[Q.argmax(axis=1)], conf, masse


def publie(conf, masse, m):
    return (masse >= m) & (masse > 0) & (conf >= SEUIL)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("modele")
    ap.add_argument("hv")
    ap.add_argument("webcam")
    a = ap.parse_args()
    b = joblib.load(a.modele)
    Xh, yh, sh = lire(a.hv)
    Xv, yv, sv = lire(a.webcam)
    assert not set(yh) & VOCAB, "le jeu hors vocabulaire contient une classe du vocabulaire"
    garde = np.isin(yv, list(VOCAB))
    Xv, yv, sv = Xv[garde], yv[garde], sv[garde]
    wh, ch, mh = predire(b, Xh)
    wv, cv, mv = predire(b, Xv)
    os.makedirs("mesures_hv", exist_ok=True)

    protocoles = {"A": "S1 S2 S3 S4".split(), "B": "S5 S01 S02 S03 S04".split()}
    lignes = []
    for m in MASSES:
        p = publie(ch, mh, m)
        ligne = {"min_mass": m, "hv_essais": len(yh), "hv_faux_messages": int(p.sum()),
                 "hv_taux_faux_pct": round(100 * p.mean(), 1)}
        for s in sorted(set(sh)):
            ligne[f"hv_taux_faux_{s}_pct"] = round(100 * p[sh == s].mean(), 1)
        for nom, signeurs in protocoles.items():
            k = np.isin(sv, signeurs)
            pv, juste = publie(cv, mv, m)[k], (wv == yv)[k]
            ligne.update({f"{nom}_essais": int(k.sum()),
                          f"{nom}_publies_justes_pct": round(100 * (pv & juste).mean(), 1),
                          f"{nom}_publies_faux_pct": round(100 * (pv & ~juste).mean(), 1),
                          f"{nom}_non_publies_pct": round(100 * (~pv).mean(), 1)})
        lignes.append(ligne)
    par_signe = []
    for c in dict.fromkeys(yh):
        k = yh == c
        vus, n = np.unique(wh[k & publie(ch, mh, 0.10)], return_counts=True)
        ligne = {"signe": c, "essais": int(k.sum()), "masse_mediane": round(float(np.median(mh[k])), 3)}
        for m in MASSES:
            ligne[f"faux_{m:.2f}"] = int(publie(ch, mh, m)[k].sum())
        ligne["lu_comme_a_0.10"] = " ".join(f"{v}({x})" for x, v in sorted(zip(n, vus), reverse=True))
        par_signe.append(ligne)
    for nom, data in (("rejet.csv", lignes), ("rejet_par_signe.csv", par_signe)):
        with open(os.path.join("mesures_hv", nom), "w", newline="", encoding="utf8") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
        print("\n" + nom)
        for d in data:
            print("  " + " | ".join(f"{k}={v}" for k, v in d.items()))


if __name__ == "__main__":
    main()
