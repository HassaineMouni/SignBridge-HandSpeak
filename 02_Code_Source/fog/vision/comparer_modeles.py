"""Les deux fichiers de modèle donnent-ils les mêmes prédictions ?
   python comparer_modeles.py gros.joblib petit.joblib testset_webcam.csv
"""
import csv, gc, os, sys
import joblib, numpy as np

f1, f2, f_csv = sys.argv[1:4]
with open(f_csv, newline="", encoding="utf8") as f:
    X = np.array([[float(r[f"f{i}"]) for i in range(82)] for r in csv.DictReader(f)], dtype="float32")

def charger(path):
    b = joblib.load(path)
    classes, P = list(b["label_encoder"].classes_), b["model"].predict_proba(X)
    print(f"{path} : {os.path.getsize(path) / 1e6:.2f} Mo, {len(classes)} classes")
    del b; gc.collect()              # un seul gros modèle en mémoire à la fois
    return classes, P

c1, P1 = charger(f1)
c2, P2 = charger(f2)
if c1 != c2:
    sys.exit("DIFFERENTS : les listes de classes ne sont pas les mêmes")
ecart = float(np.abs(P1 - P2).max())
n = int((P1.argmax(1) != P2.argmax(1)).sum())
print(f"{len(X)} vecteurs | écart maximal de probabilité : {ecart:.2e} | classes prédites différentes : {n}")
print("IDENTIQUES" if ecart <= 1e-9 else "DIFFERENTS")

# Effet avec la règle du projet (24 classes, MIN_MASS), comme dans la vision
from backends import LocalBackend, ALLOWED

with open(f_csv, newline="", encoding="utf8") as f:
    lignes = list(csv.DictReader(f))
y = np.array([r["classe"] for r in lignes], dtype=object)
s = np.array([r["signer_id"] for r in lignes])
vocab = np.isin(y, sorted(ALLOWED))
protocoles = {"A": vocab & np.isin(s, ["S1", "S2", "S3", "S4"]),
              "B": vocab & np.isin(s, ["S5", "S01", "S02", "S03", "S04"])}
res = []
for path in (f1, f2):
    be = LocalBackend(path)
    mots, conf, _ = be.classify_batch(X)
    mots = np.array([m or "(rejet)" for m in mots], dtype=object)
    res.append((mots, np.where(conf >= 0.40, mots, "(rien)")))   # seuil de publication
    del be; gc.collect()
    for nom, k in protocoles.items():
        print(f"{path} | protocole {nom} : {int(k.sum())} essais, exactitude {100 * (mots[k] == y[k]).mean():.2f} %")
print(f"Sur {int(vocab.sum())} essais du vocabulaire : {int((res[0][0] != res[1][0])[vocab].sum())} décision(s) différente(s), "
      f"{int((res[0][1] != res[1][1])[vocab].sum())} différence(s) de mot publié (seuil 0,40)")
