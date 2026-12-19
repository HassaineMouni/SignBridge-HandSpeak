"""Analyse des rejets par la règle de masse (MIN_MASS) sur testset_webcam.csv.

Usage : python analyse_rejets.py --model model_compresse.joblib --csv testset_webcam.csv --signers S5,S01,S02,S03,S04
Sorties [M] : où va la probabilité des essais rejetés, et l'exactitude selon la valeur de MIN_MASS.
ATTENTION : le jeu de test ne contient que des signes DU vocabulaire. Il montre donc le coût de la
règle, pas son bénéfice (ne pas publier un signe hors vocabulaire), qui n'est pas mesuré.
"""
import argparse
from collections import Counter
import numpy as np
from backends import LocalBackend, ALLOWED, MIN_MASS
from calibrer_seuil import load

ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True); ap.add_argument("--csv", default="testset_webcam.csv")
ap.add_argument("--signers", required=True)
a = ap.parse_args()
X, y, s = load(a.csv)
y = np.array([str(v) for v in y], dtype=object)
k = np.isin(s, a.signers.split(",")) & np.isin(y, sorted(ALLOWED))
X, y = X[k], y[k]
be = LocalBackend(a.model)
P = be.model.predict_proba(X.astype("float32"))
names = np.array([str(c) for c in be.le.classes_])
mass = P[:, be.idx].sum(axis=1)
print(f"{len(y)} essais (classes du vocabulaire actuel). Rejets à MIN_MASS={MIN_MASS} : {(mass < MIN_MASS).sum()}")

rej = mass < MIN_MASS
top_all = names[P.argmax(axis=1)]
print("\nEssais rejetés : classe attendue -> classe la plus probable sur les 175 (hors vocabulaire en général)")
for (t, p), n in Counter(zip(y[rej], top_all[rej])).most_common(12):
    print(f"  {t} -> {p} : {n}")
q = np.percentile(mass[rej], [10, 50, 90]) if rej.any() else [0, 0, 0]
print(f"Masse des rejetés (percentiles 10/50/90) : {q[0]:.3f} / {q[1]:.3f} / {q[2]:.3f}")

print("\nExactitude top-1 sans seuil de confiance, selon MIN_MASS [M] :")
Q = np.zeros_like(P); Q[:, be.idx] = P[:, be.idx]
best = names[(Q / np.maximum(mass, 1e-12)[:, None]).argmax(axis=1)]
for m in (0.10, 0.05, 0.02, 0.01, 0.0):
    ok = (mass >= m) & (best == y)
    print(f"  MIN_MASS={m:<5} : {100 * ok.mean():5.1f} %  (rejets : {(mass < m).sum()})")
