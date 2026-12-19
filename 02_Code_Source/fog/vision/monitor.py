"""Détecteur de dérive (Jalon 3) : si la confiance moyenne des 50 dernières prédictions
passe sous 80 % de la confiance de référence, le Fog publie une alerte sur fog/drift ;
elle s'éteint quand la confiance remonte (90 % de la référence, hystérésis).

Usage :
  python monitor.py --calibrate --model model_optimise.joblib --csv testset_webcam.csv --signers S01,S02,S03,S04
      -> calcule la confiance moyenne de référence (à passer à infer_and_publish.py --baseline)
  python monitor.py --simulate --model model_optimise.joblib --csv testset_webcam.csv --baseline 0.60
      -> test de LOGIQUE sur le CSV (normal -> dégradé -> normal). Ce n'est PAS le test filmé.
"""
import argparse, json, time
from collections import deque

TOPIC_DRIFT = "m2i2a/equipe26/fog/drift"


class DriftMonitor:
    def __init__(self, baseline, window=50, ratio=0.8, recover=0.9):
        self.baseline, self.window, self.ratio, self.recover = baseline, window, ratio, recover
        self.buf, self.drift = deque(maxlen=window), False

    def update(self, conf):
        """À appeler pour chaque prédiction (image avec main). Renvoie un message à publier
        quand l'état CHANGE, sinon None."""
        self.buf.append(conf)
        if len(self.buf) < self.window:
            return None
        mean = sum(self.buf) / len(self.buf)
        if not self.drift and mean < self.ratio * self.baseline:
            self.drift = True
        elif self.drift and mean >= self.recover * self.baseline:
            self.drift = False
        else:
            return None
        return {"ts": int(time.time() * 1000), "state": "drift" if self.drift else "ok",
                "conf_moy": round(mean, 3), "baseline": round(self.baseline, 3)}


def publish_drift(client, msg):
    payload = json.dumps(msg)
    print("->", TOPIC_DRIFT, payload)
    if client is not None:
        client.publish(TOPIC_DRIFT, payload, qos=1)


if __name__ == "__main__":
    import numpy as np
    from backends import LocalBackend
    from calibrer_seuil import load
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True); ap.add_argument("--csv", default="testset_webcam.csv")
    ap.add_argument("--signers", help="signeurs utilisés (ex. S01,S02,S03,S04)")
    ap.add_argument("--calibrate", action="store_true"); ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--baseline", type=float)
    a = ap.parse_args()
    X, y, s = load(a.csv)
    if a.signers:
        k = np.isin(s, a.signers.split(",")); X, y, s = X[k], y[k], s[k]
    be = LocalBackend(a.model)
    if a.calibrate:
        _, c, _ = be.classify_batch(X)
        print(f"Confiance moyenne de référence [M] sur {len(X)} essais : {c.mean():.3f}")
        print(f"Seuil d'alerte (80 %) : {0.8 * c.mean():.3f} | extinction (90 %) : {0.9 * c.mean():.3f}")
    if a.simulate:
        assert a.baseline, "donne --baseline (valeur de --calibrate)"
        rng = np.random.default_rng(0)
        idx = rng.permutation(len(X))[:150]
        sd = X.std(axis=0)
        phases = [("normal", X[idx[:60]]),
                  ("dégradé (bruit sur les caractéristiques)", X[idx[60:110]] + rng.normal(0, 1.0, (50, 82)) * sd),
                  ("normal", X[idx[110:]])]
        dm = DriftMonitor(a.baseline)
        for nom, Xp in phases:
            _, c, _ = be.classify_batch(Xp)
            print(f"\nPhase {nom} : confiance moyenne {c.mean():.3f}")
            for v in c:
                m = dm.update(float(v))
                if m:
                    print("  changement d'état ->", m)
