"""Diagnostic des erreurs sur testset_webcam.csv : où le modèle se trompe, et pour quel signeur.

Usage : python diagnostic.py --model model_optimise.joblib --csv testset_webcam.csv --out mesures
Mesures [M] sans seuil, vocabulaire restreint (comme infer_and_publish.py).
"""
import argparse, csv, os
from collections import Counter
import numpy as np
from backends import LocalBackend
from calibrer_seuil import load

ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True); ap.add_argument("--csv", default="testset_webcam.csv")
ap.add_argument("--out", default="mesures")
ap.add_argument("--signers", help="garder seulement ces signeurs, ex. S1,S2,S3,S4")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)

X, y, s = load(a.csv)
if a.signers:
    keep = np.isin(s, a.signers.split(","))
    X, y, s = X[keep], y[keep], s[keep]
    print(f"Signeurs gardés : {a.signers} ({len(y)} lignes)")
words, conf, mass = LocalBackend(a.model).classify_batch(X)
words = np.array([w if w is not None else "(rejet)" for w in words], dtype=object)
ok = words == y
signers = sorted(set(map(str, s)))
classes = sorted(set(map(str, y)))

print("Exactitude par classe et par signeur [M] (%) :")
print("classe | " + " | ".join(f"{g:>4}" for g in signers) + " | tous")
for c in classes:
    cells = []
    for g in signers:
        m = (y == c) & (s == g)
        cells.append(f"{100 * ok[m].mean():4.0f}" if m.sum() else "   -")
    print(f"{c:>6} | " + " | ".join(cells) + f" | {100 * ok[y == c].mean():4.0f}")

def top(mask, titre, k=12):
    cnt = Counter((str(t), str(p)) for t, p, o, m in zip(y, words, ok, mask) if m and not o)
    tot = Counter(str(t) for t, m in zip(y, mask) if m)
    print(f"\n{titre} : confusions les plus fréquentes (vrai -> prédit)")
    for (t, p), n in cnt.most_common(k):
        print(f"  {t} -> {p} : {n}/{tot[t]} ({100 * n / tot[t]:.0f}% des essais de {t})")

top(np.ones(len(y), bool), "Tous signeurs")
if "S5" in set(map(str, s)) and len(set(map(str, s))) > 1:
    top(s != "S5", "Sans S5")
print("\nConfiance moyenne [M] : bien reconnus %.2f | mal reconnus %.2f" % (conf[ok].mean(), conf[~ok].mean()))
print("Rejets (masse < 0,10) :", int((words == "(rejet)").sum()), "essais")

M = np.zeros((len(classes), len(classes) + 1), int)
cols = classes + ["(rejet)"]
for t, p in zip(y, words):
    M[classes.index(str(t)), cols.index(str(p))] += 1
with open(os.path.join(a.out, "confusion.csv"), "w", newline="", encoding="utf8") as f:
    w = csv.writer(f); w.writerow(["vrai\\predit"] + cols)
    for c, row in zip(classes, M): w.writerow([c] + list(row))
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(9, 8))
R = M / M.sum(axis=1, keepdims=True)
im = ax.imshow(R, cmap="Blues", vmin=0, vmax=1)
ax.set_xticks(range(len(cols))); ax.set_xticklabels(cols, fontsize=7); ax.set_yticks(range(len(classes))); ax.set_yticklabels(classes, fontsize=7)
ax.set_xlabel("prédit"); ax.set_ylabel("vrai"); ax.set_title("Matrice de confusion normalisée [M] (tous signeurs, sans seuil)")
fig.colorbar(im, ax=ax, fraction=0.04); fig.tight_layout(); fig.savefig(os.path.join(a.out, "confusion.png"), dpi=150)
print(f"\nÉcrit : {a.out}/confusion.csv et confusion.png")
