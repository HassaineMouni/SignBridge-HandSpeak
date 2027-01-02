"""Banc de mesure final : S1 (Cloud), S2 (Fog), S3 (Edge émulé). Tâche 4.

Usage, depuis fog/vision avec l'API démarrée et la variable API_KEY définie :
  python bench_final.py --model model_compresse.joblib --csv testset_webcam.csv ^
         --url http://127.0.0.1:8000 --edge-header ../../edge/model_edge_24.h

Écrit dans mesures_final/ : qualite.csv, latence.csv (une ligne par appel), octets.csv, contexte.csv.
Les tableaux et graphiques sont produits ensuite à partir de ces fichiers.
Étiquettes : [M] mesuré ici, [E] estimé.
"""
import argparse
import csv
import json
import os
import platform
import socket
import time

import numpy as np
from sklearn.metrics import f1_score

from backends import ALLOWED, CloudBackend, LocalBackend

PROTOCOLES = {"A": "S1 S2 S3 S4".split(), "B": "S5 S01 S02 S03 S04".split()}
SERIES, REPS = 3, 100


def lire(path):
    with open(path, newline="", encoding="utf8") as f:
        r = [x for x in csv.DictReader(f) if x["classe"] in ALLOWED]
    X = np.array([[float(x[f"f{i}"]) for i in range(82)] for x in r], dtype="float32")
    return X, np.array([x["classe"] for x in r]), np.array([x["signer_id"] for x in r])


def charger_edge(header):
    """Traduit la forêt C exportée par micromlgen en Python (même vote majoritaire que l'ESP32)."""
    texte = open(header, encoding="utf8").read()
    corps = texte[texte.index("// tree #1"):texte.index("// return argmax")]
    n = int(texte.split("uint8_t votes[")[1].split("]")[0])
    code, prof = ["def predire(x):", f"    votes = [0] * {n}"], 1
    for ligne in (l.strip() for l in corps.splitlines()):
        pad = "    " * prof
        if not ligne or ligne.startswith("//"):
            continue
        if ligne.startswith("if (") and ligne.endswith("{"):
            code.append(f"{pad}if {ligne[4:ligne.rindex(')')]}:")
            prof += 1
        elif ligne == "else {":
            code.append(f"{pad}else:")
            prof += 1
        elif ligne == "}":
            prof -= 1
        elif ligne.startswith("votes["):
            code.append(pad + ligne.rstrip(";"))
        else:
            raise ValueError(f"ligne C non reconnue : {ligne}")
    code.append("    return votes.index(max(votes))")
    env = {}
    exec("\n".join(code), env)
    return env["predire"]


def qualite(scen, mots, y, s):
    pred = np.array([m if m is not None else "(rejet)" for m in mots])
    lignes = []
    for nom, k in (("A", np.isin(s, PROTOCOLES["A"])), ("B", np.isin(s, PROTOCOLES["B"])),
                   ("tous", np.ones(len(y), bool))):
        lignes.append({"scenario": scen, "protocole": nom, "essais": int(k.sum()),
                       "exactitude_pct": round(100 * float((pred[k] == y[k]).mean()), 2),
                       "f1_macro": round(float(f1_score(y[k], pred[k], average="macro",
                                                        labels=sorted(set(y[k])), zero_division=0)), 4),
                       "etiquette": "[M]"})
    return lignes


def chrono(scen, appel, vecteurs):
    for x in vecteurs[:5]:                      # échauffement, non compté
        appel(x)
    lignes = []
    for serie in range(1, SERIES + 1):
        for i, x in enumerate(vecteurs):
            t = time.perf_counter()
            appel(x)
            lignes.append({"scenario": scen, "serie": serie, "rep": i + 1,
                           "ms": round((time.perf_counter() - t) * 1000, 3)})
        ms = [l["ms"] for l in lignes if l["serie"] == serie]
        print(f"{scen} série {serie} : médiane {np.median(ms):.1f} ms, p95 {np.percentile(ms, 95):.1f} ms")
    return lignes


def rtt_tcp(hote, port, n=20):
    """Temps d'ouverture d'une connexion TCP (un aller-retour réseau), en ms."""
    ms = []
    for _ in range(n):
        try:
            ip = socket.gethostbyname(hote)      # résolution DNS hors chronomètre
            t = time.perf_counter()
            socket.create_connection((ip, port), timeout=5).close()
            ms.append((time.perf_counter() - t) * 1000)
        except OSError:
            pass
        time.sleep(0.2)
    return ms


def ecrire(nom, lignes):
    with open(os.path.join("mesures_final", nom), "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0]))
        w.writeheader()
        w.writerows(lignes)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True)
    ap.add_argument("--csv", default="testset_webcam.csv")
    ap.add_argument("--url", required=True)
    ap.add_argument("--edge-header", required=True)
    ap.add_argument("--distant", default="broker.hivemq.com:1883", help="serveur pour estimer le délai réseau")
    a = ap.parse_args()
    os.makedirs("mesures_final", exist_ok=True)
    X, y, s = lire(a.csv)
    print(f"{len(y)} essais sur le vocabulaire")
    reps = X[np.random.default_rng(0).choice(len(X), size=REPS, replace=False)]

    # S2 : modèle sur le PC
    local = LocalBackend(a.model)
    q = qualite("S2", local.classify_batch(X)[0], y, s)
    lat = chrono("S2", local.classify, reps)

    # S1 : API REST
    cloud = CloudBackend(a.url)
    print("S1 : envoi de tous les essais à l'API (plusieurs minutes)")
    mots = [cloud.classify(x)[0] for x in X]
    if cloud.errors:
        raise SystemExit(f"{cloud.errors} appels à l'API ont échoué : vérifier l'API et API_KEY, puis relancer.")
    q += qualite("S1", mots, y, s)
    envoyes, recus = [], []

    def appel_cloud(x):
        corps = json.dumps({"features": [float(v) for v in x]})
        r = cloud.requests.post(cloud.url + "/predict", data=corps, timeout=10,
                                headers={"Content-Type": "application/json", **cloud.headers})
        r.raise_for_status()                    # une erreur ne doit jamais être chronométrée
        envoyes.append(len(corps))
        recus.append(len(r.content))

    lat += chrono("S1", appel_cloud, reps)

    # S3 : forêt C de l'ESP32, émulée sur le PC (qualité seulement ; le temps vient de l'ESP32)
    import joblib
    classes = joblib.load(os.path.join(os.path.dirname(a.edge_header), "..", "ia", "model_24.joblib"))["classes"]
    edge = charger_edge(a.edge_header)
    q += qualite("S3", [str(classes[edge(x)]) for x in X.tolist()], y, s)

    ecrire("qualite.csv", q)
    ecrire("latence.csv", lat)
    ecrire("octets.csv", [
        {"scenario": "S1", "sens": "envoyes", "octets": round(float(np.mean(envoyes)), 1), "etiquette": "[M]"},
        {"scenario": "S1", "sens": "recus", "octets": round(float(np.mean(recus)), 1), "etiquette": "[M]"},
        {"scenario": "S2", "sens": "envoyes", "octets": 0, "etiquette": "[M]"},
    ])
    hote, port = a.distant.split(":")
    ms = rtt_tcp(hote, int(port))
    ecrire("contexte.csv", [
        {"cle": "machine", "valeur": f"{platform.system()} {platform.release()} | {platform.processor()}"},
        {"cle": "date", "valeur": time.strftime("%Y-%m-%d %H:%M")},
        {"cle": "serveur_distant", "valeur": a.distant},
        {"cle": "rtt_tcp_mesures", "valeur": len(ms)},
        {"cle": "rtt_tcp_median_ms", "valeur": round(float(np.median(ms)), 1) if ms else "non mesuré"},
    ])
    for l in q:
        print(l["scenario"], l["protocole"], l["essais"], l["exactitude_pct"], l["f1_macro"])
    print("Terminé : envoyer les 4 fichiers du dossier mesures_final/")


if __name__ == "__main__":
    main()
