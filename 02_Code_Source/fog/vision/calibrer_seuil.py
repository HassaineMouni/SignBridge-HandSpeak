"""Recalibrage du seuil de confiance sur testset_webcam.csv (Jalon 3).

Usage :
    python calibrer_seuil.py --model model_optimise.joblib --csv testset_webcam.csv \
        --cal S1,S2 --test S3,S4 --out mesures

Règle : on choisit le seuil sur les signeurs de CALIBRATION, puis on le vérifie sur
d'AUTRES signeurs (TEST). Jamais le même signeur des deux côtés.
Toutes les valeurs produites sont des mesures [M] sur ce jeu de test.
"""
import argparse, csv, os
from collections import Counter
import numpy as np
from backends import LocalBackend, ALLOWED

THRESHOLDS = [round(t, 2) for t in np.arange(0.20, 0.801, 0.05)]


def load(path):
    X, y, s = [], [], []
    with open(path, newline="", encoding="utf8") as f:
        for r in csv.DictReader(f):
            if r["classe"] not in ALLOWED:      # classes retirées du vocabulaire (z, 2, 6)
                continue
            X.append([float(r[f"f{i}"]) for i in range(82)]); y.append(r["classe"]); s.append(r["signer_id"])
    return np.array(X, dtype="float32"), np.array(y), np.array(s)


def table(pred, conf, y):
    """Une ligne par seuil : messages corrects (part des essais), précision des messages publiés,
    couverture (part des essais publiés), faux, rejetés."""
    n, rows = len(y), []
    for t in THRESHOLDS:
        pub = np.array([p is not None for p in pred]) & (conf >= t)
        ok = pub & (np.array(pred, dtype=object) == y)
        rows.append(dict(seuil=t, n=n, publies=int(pub.sum()), corrects=int(ok.sum()),
                         faux=int(pub.sum() - ok.sum()), rejetes=int(n - pub.sum()),
                         part_corrects=ok.sum() / n,
                         precision_publies=(ok.sum() / pub.sum()) if pub.sum() else float("nan"),
                         couverture=pub.sum() / n))
    return rows


def show(title, rows):
    print(f"\n{title}  (n={rows[0]['n']})")
    print("seuil | publiés | corrects | faux | rejetés | corrects/essais | précision publiés")
    for r in rows:
        print(f"{r['seuil']:.2f}  | {r['publies']:7d} | {r['corrects']:8d} | {r['faux']:4d} | {r['rejetes']:7d} |"
              f" {100*r['part_corrects']:14.1f}% | {100*r['precision_publies']:.1f}%")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True); ap.add_argument("--csv", default="testset_webcam.csv")
    ap.add_argument("--cal", required=True); ap.add_argument("--test", required=True)
    ap.add_argument("--target", type=float, default=0.95, help="précision visée sur les messages publiés")
    ap.add_argument("--out", default="mesures")
    a = ap.parse_args()
    cal, tst = a.cal.split(","), a.test.split(",")
    assert not set(cal) & set(tst), "un signeur ne peut pas être en calibration ET en test"
    X, y, s = load(a.csv)
    words, conf, mass = LocalBackend(a.model).classify_batch(X)
    words = np.array(words, dtype=object)
    os.makedirs(a.out, exist_ok=True)

    print(f"{len(y)} lignes, signeurs : {dict(Counter(map(str, s)))}")
    top1 = words == y
    print(f"Exactitude top-1 SANS seuil [M] : {100*top1.mean():.1f}% ({top1.sum()}/{len(y)})")
    for sg in sorted(set(s)):
        m = s == sg
        print(f"  {sg} : {100*top1[m].mean():.1f}%")
    pc = {c: top1[y == c].mean() for c in sorted(set(y))}
    print("Classes les plus faibles :", ", ".join(f"{c}={100*v:.0f}%" for c, v in sorted(pc.items(), key=lambda kv: kv[1])[:6]))

    mc, mt = np.isin(s, cal), np.isin(s, tst)
    tc, tt = table(words[mc], conf[mc], y[mc]), table(words[mt], conf[mt], y[mt])
    show(f"CALIBRATION {cal}", tc); show(f"TEST {tst}", tt)

    good = [r for r in tc if r["publies"] and r["precision_publies"] >= a.target]
    choisi = min(good, key=lambda r: r["seuil"])["seuil"] if good else None
    print(f"\nSeuil retenu sur la calibration (plus petit seuil avec précision >= {a.target:.0%}) :",
          choisi if choisi is not None else "aucun (cible non atteinte)")
    if choisi is not None:
        r = next(r for r in tt if r["seuil"] == choisi)
        print(f"Sur le TEST à ce seuil [M] : {r['corrects']}/{r['n']} corrects ({100*r['part_corrects']:.1f}%), "
              f"précision {100*r['precision_publies']:.1f}%, couverture {100*r['couverture']:.1f}%, faux {r['faux']}")
    ancien = next(r for r in tt if abs(r["seuil"] - 0.40) < 1e-9)
    print(f"Ancien seuil 0,40 sur le TEST [M] : {ancien['corrects']}/{ancien['n']} corrects, "
          f"précision {100*ancien['precision_publies']:.1f}%, couverture {100*ancien['couverture']:.1f}%")

    for nom, rows in (("cal", tc), ("test", tt)):
        with open(os.path.join(a.out, f"seuil_{nom}.csv"), "w", newline="", encoding="utf8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for axx, rows, t in ((ax[0], tc, f"Calibration {cal}"), (ax[1], tt, f"Test {tst}")):
        x = [r["seuil"] for r in rows]
        axx.plot(x, [100*r["part_corrects"] for r in rows], label="messages corrects / essais")
        axx.plot(x, [100*r["precision_publies"] for r in rows], label="précision des messages publiés")
        axx.plot(x, [100*r["couverture"] for r in rows], label="couverture (publiés / essais)")
        axx.axvline(0.40, ls=":", c="gray"); axx.set_title(t + " [M]"); axx.set_xlabel("seuil de confiance"); axx.grid(alpha=.3)
    ax[0].set_ylabel("%"); ax[0].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(a.out, "seuil_courbes.png"), dpi=150)
    print(f"\nFichiers écrits dans {a.out}/ : seuil_cal.csv, seuil_test.csv, seuil_courbes.png")


if __name__ == "__main__":
    main()
