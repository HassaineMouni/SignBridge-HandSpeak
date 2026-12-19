"""Résumé par protocole (A = à l'aveugle, B = avec retour du modèle) et par variante de vocabulaire.

Usage :
  python resume_protocoles.py --model model_optimise.joblib --csv testset_webcam.csv \
      --A S1,S2,S3,S4 --B S5,S01,S02,S03,S04

Variantes [M], sans seuil :
  base      : 26 classes, prédiction exacte demandée
  équiv.    : f=9, v=2, w=6 comptés comme équivalents (même forme de main en ASL)
  sans X    : les classes de --retirer (défaut f,v,w ; ex. --retirer 2,6) retirées du vocabulaire ET du test
"""
import argparse
import numpy as np
from backends import LocalBackend, ALLOWED
from calibrer_seuil import load

EQUIV = {"f": "9", "v": "2", "w": "6"}
ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True); ap.add_argument("--csv", default="testset_webcam.csv")
ap.add_argument("--retirer", default="f,v,w", help="classes retirées du vocabulaire ET du test (ex. 2,6)")
ap.add_argument("--A", required=True); ap.add_argument("--B", required=True)
a = ap.parse_args()
X, y, s = load(a.csv)
y = np.array([str(v) for v in y], dtype=object); s = np.array([str(v) for v in s])

def pred(allowed=None):
    w, c, _ = LocalBackend(a.model, allowed).classify_batch(X)
    return np.array([v if v is not None else "(rejet)" for v in w], dtype=object), c

base_w, base_c = pred()
RET = set(a.retirer.split(","))
red_w, red_c = pred(ALLOWED - RET)
canon = lambda arr: np.array([EQUIV.get(v, v) for v in arr], dtype=object)
keep = ~np.isin(y, list(RET))

print("Exactitude sans seuil [M] (%) | n")
print(f"protocole      | base         | équiv. f=9 v=2 w=6 | sans {a.retirer} ({26 - len(RET & set(c for c in y))} cl.)")
for nom, ids in (("A aveugle", a.A), ("B avec retour", a.B)):
    m = np.isin(s, ids.split(","))
    b = (base_w[m] == y[m]).mean()
    e = (canon(base_w[m]) == canon(y[m])).mean()
    mk = m & keep
    r = (red_w[mk] == y[mk]).mean()
    print(f"{nom:14} | {100*b:5.1f} ({m.sum():4d}) | {100*e:5.1f}              | {100*r:5.1f} ({mk.sum():4d})")
