"""Banc de mesure S1 (Cloud) / S2 (Fog local) / S3 (Edge), version 0 (Jalon 3).

Usage (S2 seul, sans réseau) :
  python bench_s1s2s3.py --model model_optimise.joblib --csv testset_webcam.csv --signers S5,S01,S02,S03,S04
Avec le Cloud (adresse de l'API de Lyna) et une image de webcam pour H1 :
  ... --url http://IP:8000 --image frame.jpg
Avec les résultats Edge (CSV idx,pred,true,us exporté du journal edge/word) :
  ... --edge-log edge_resultats.csv

Un scénario dont l'entrée manque est SAUTÉ et écrit « non mesuré » : rien n'est inventé.
Étiquettes : [M] mesuré ici, [I] indiqué par l'appareil (micros() de l'ESP32 simulé), [E] estimé.
Sorties : <out>/bench_s1s2s3.csv, <out>/bench_latence.png, <out>/bench_octets.png
"""
import argparse, csv, json, os, time
import numpy as np
from sklearn.metrics import f1_score
from backends import LocalBackend, CloudBackend, ALLOWED
from calibrer_seuil import load

rows_out = []

def add(scen, metric, value, unit, tag, note=""):
    rows_out.append(dict(scenario=scen, metrique=metric, valeur=value, unite=unit, etiquette=tag, remarque=note))
    print(f"{scen:12} {metric:34} {value!s:>10} {unit:6} {tag}  {note}")

def lat_stats(scen, ms, tag, note=""):
    ms = np.array(ms)
    for k, v in (("latence moyenne", ms.mean()), ("latence écart-type", ms.std()),
                 ("latence médiane", np.median(ms)), ("latence p95", np.percentile(ms, 95))):
        add(scen, k, round(float(v), 2), "ms", tag, note)

def quality(scen, true, pred, tag="[M]", note=""):
    pred = np.array([p if p is not None else "(rejet)" for p in pred], dtype=object)
    add(scen, "exactitude top-1 (sans seuil)", round(100 * float((pred == true).mean()), 1), "%", tag, note)
    add(scen, "F1 macro", round(float(f1_score(true, pred, average="macro", labels=sorted(set(true)), zero_division=0)), 3), "", tag, note)

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--model", required=True); ap.add_argument("--csv", default="testset_webcam.csv")
ap.add_argument("--signers", required=True); ap.add_argument("--reps", type=int, default=100)
ap.add_argument("--url"); ap.add_argument("--image"); ap.add_argument("--edge-log")
ap.add_argument("--out", default="mesures")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)

X, y, s = load(a.csv)
y = np.array([str(v) for v in y], dtype=object)
keep = np.isin(s, a.signers.split(",")) & np.isin(y, sorted(ALLOWED))
X, y = X[keep], y[keep]
print(f"Jeu de test : {len(y)} essais ({a.signers}), classes du vocabulaire actuel uniquement\n")
rng = np.random.default_rng(0)
rep_idx = rng.choice(len(X), size=min(a.reps, len(X)), replace=False)
json_bytes = lambda x: len(json.dumps({"features": [float(v) for v in x]}))

# ---------- S2 : Fog local
t0 = time.perf_counter(); local = LocalBackend(a.model); t_load = (time.perf_counter() - t0) * 1000
words, _, _ = local.classify_batch(X)
quality("S2 local", y, words)
ms = []
for i in rep_idx:
    t = time.perf_counter(); local.classify(X[i]); ms.append((time.perf_counter() - t) * 1000)
lat_stats("S2 local", ms, "[M]", f"{len(rep_idx)} répétitions, sans MediaPipe")
add("S2 local", "octets échangés par prédiction", 0, "o", "[M]", "aucun envoi réseau")
add("S2 local", "taille du modèle", round(os.path.getsize(a.model) / 1e6, 2), "Mo", "[M]")
add("S2 local", "temps de chargement du modèle", round(t_load, 0), "ms", "[M]")

# ---------- S1 : Cloud
if a.url:
    cloud = CloudBackend(a.url)
    cw = [cloud.classify(x)[0] for x in X]
    quality("S1 cloud", y, cw, note="vocabulaire = celui de l'API")
    ms, up, down = [], [], []
    for i in rep_idx:
        body = json.dumps({"features": [float(v) for v in X[i]]})
        t = time.perf_counter()
        r = cloud.requests.post(cloud.url + "/predict", data=body, headers={"Content-Type": "application/json"}, timeout=cloud.timeout)
        ms.append((time.perf_counter() - t) * 1000); up.append(len(body)); down.append(len(r.content))
    lat_stats("S1 cloud", ms, "[M]", f"{len(rep_idx)} répétitions, aller-retour HTTP")
    add("S1 cloud", "octets envoyés par prédiction (82 valeurs)", int(np.mean(up)), "o", "[M]", "corps JSON, sans en-têtes HTTP")
    add("S1 cloud", "octets reçus par prédiction", int(np.mean(down)), "o", "[M]")
    if a.image:
        import cv2
        img = cv2.imread(a.image)
        ok, jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
        add("S1 vidéo", "octets d'une image JPEG (qualité 80)", len(jpg), "o", "[M]", f"image {img.shape[1]}x{img.shape[0]}")
        add("S1 vidéo", "rapport JPEG / JSON des 82 valeurs", round(len(jpg) / np.mean(up), 1), "x", "[M]", "test de H1")
else:
    add("S1 cloud", "tout", "non mesuré", "", "-", "adresse de l'API manquante (--url)")

# ---------- S3 : Edge
if a.edge_log:
    E = list(csv.DictReader(open(a.edge_log, newline="", encoding="utf8")))
    ep, et = [r["pred"] for r in E], np.array([r["true"] for r in E], dtype=object)
    quality("S3 edge", et, ep, tag="[M]", note=f"{len(E)} vecteurs du jeu de test Edge (autre jeu que la webcam)")
    lat_stats("S3 edge", [float(r["us"]) / 1000 for r in E], "[I]", "micros() du simulateur Wokwi")
    add("S3 edge", "octets d'un message edge/word", len(json.dumps({"ts": 1797600000000, "idx": 12, "cls": 7, "us": 850})), "o", "[E]", "message type construit, à remplacer par la taille lue dans le journal")
else:
    add("S3 edge", "tout", "non mesuré", "", "-", "journal edge/word manquant (--edge-log)")

with open(os.path.join(a.out, "bench_s1s2s3.csv"), "w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows_out[0])); w.writeheader(); w.writerows(rows_out)

import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
def get(sc, m):
    for r in rows_out:
        if r["scenario"] == sc and r["metrique"] == m and not isinstance(r["valeur"], str): return r["valeur"]
fig, ax = plt.subplots(figsize=(6, 4))
sc = [c for c in ("S1 cloud", "S2 local", "S3 edge") if get(c, "latence moyenne") is not None]
ax.bar(sc, [get(c, "latence moyenne") for c in sc], yerr=[get(c, "latence écart-type") for c in sc], capsize=4)
ax.set_ylabel("ms (moyenne ± écart-type)"); ax.set_title("Latence de classification (S3 en [I], autres en [M])")
fig.tight_layout(); fig.savefig(os.path.join(a.out, "bench_latence.png"), dpi=150)
fig, ax = plt.subplots(figsize=(6, 4))
b = {"S2 local": 0, "S1 cloud": (get("S1 cloud", "octets envoyés par prédiction (82 valeurs)") or 0) + (get("S1 cloud", "octets reçus par prédiction") or 0),
     "S3 edge": get("S3 edge", "octets d'un message edge/word") or 0}
b = {k: v for k, v in b.items() if k == "S2 local" or get(k, "latence moyenne") is not None}
ax.bar(list(b), list(b.values())); ax.set_ylabel("octets par prédiction"); ax.set_title("Octets échangés par prédiction [M]")
fig.tight_layout(); fig.savefig(os.path.join(a.out, "bench_octets.png"), dpi=150)
print(f"\nÉcrit dans {a.out}/ : bench_s1s2s3.csv, bench_latence.png, bench_octets.png")
