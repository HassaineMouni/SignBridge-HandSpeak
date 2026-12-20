"""Backends de classification SignBridge : même interface classify(x) -> (mot, confiance).

x = vecteur de 82 caractéristiques (features.py). Le reste du script ne change pas
quand on passe de local à cloud (S2 / S1). Le mode edge est mesuré à part (S3).
"""
import numpy as np

# Vocabulaire de la démo (à garder identique à infer_and_publish.py)
ALLOWED = set(list("013457" + "89") + list("bcdfghiklpruvwxy"))   # 24 classes (z, 2 et 6 exclus)
MIN_MASS = 0.10          # part minimale de probabilité sur le vocabulaire autorisé


class LocalBackend:
    """S2 : le modèle tourne sur le PC Fog."""
    name = "local"

    def __init__(self, path, allowed=None):
        import joblib
        b = joblib.load(path)
        self.model, self.le = b["model"], b["label_encoder"]
        allowed = ALLOWED if allowed is None else set(allowed)
        self.idx = [i for i, c in enumerate(self.le.classes_) if c in allowed]

    def classify_batch(self, X):
        """X : (n, 82). Renvoie (mots, confiances, masses) avec renormalisation sur ALLOWED,
        SANS seuil (le seuil est appliqué par l'appelant)."""
        P = self.model.predict_proba(np.asarray(X, dtype="float32"))
        Q = np.zeros_like(P)
        Q[:, self.idx] = P[:, self.idx]
        mass = Q.sum(axis=1)
        ok = mass >= MIN_MASS
        Q[ok] /= mass[ok, None]
        best = Q.argmax(axis=1)
        conf = np.where(ok, Q[np.arange(len(Q)), best], 0.0)
        words = [str(self.le.classes_[b]) if o else None for b, o in zip(best, ok)]
        return words, conf, mass

    def classify(self, x):
        w, c, _ = self.classify_batch(np.asarray(x).reshape(1, -1))
        return w[0], float(c[0])


class CloudBackend:
    """S1 : les 82 valeurs partent vers l'API REST du Cloud (POST /predict).
    L'API renvoie {"word","conf","mass"} et renormalise sur SON vocabulaire (variable API_VOCAB).
    ATTENTION : ce vocabulaire doit être le même que le nôtre (ALLOWED ci-dessus), sinon
    la comparaison S1 / S2 est faussée."""
    name = "cloud"

    def __init__(self, url, timeout=3):
        import requests
        self.url, self.timeout, self.requests = url.rstrip("/"), timeout, requests
        self.errors, self.down = 0, False   # robustesse : une API en panne ne doit pas arrêter la vision

    def classify(self, x):
        """Renvoie (None, None) si l'API ne répond pas : l'appelant ignore l'image (ni mot, ni dérive)."""
        try:
            r = self.requests.post(self.url + "/predict",
                                   json={"features": [float(v) for v in np.asarray(x).reshape(-1)]},
                                   timeout=self.timeout)
            r.raise_for_status()
            j = r.json()
        except (self.requests.exceptions.RequestException, ValueError) as e:
            self.errors += 1
            if not self.down or self.errors % 20 == 0:
                print(f"[CLOUD] API injoignable ({type(e).__name__}) : {self.errors} échec(s), image ignorée", flush=True)
            self.down = True
            return None, None
        if self.down:
            print(f"[CLOUD] API de nouveau joignable après {self.errors} échec(s)", flush=True)
            self.down = False
        # même règle que LocalBackend : masse sur le vocabulaire < MIN_MASS -> pas de réponse
        if j.get("mass") is not None and float(j["mass"]) < MIN_MASS:
            return None, 0.0
        return j["word"], float(j["conf"])
