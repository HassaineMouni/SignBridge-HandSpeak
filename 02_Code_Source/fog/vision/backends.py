"""Backends de classification SignBridge : même interface classify(x) -> (mot, confiance).

x = vecteur de 82 caractéristiques (features.py). Le reste du script ne change pas
quand on passe de local à cloud (S2 / S1). Le mode edge est mesuré à part (S3).
"""
import threading
import time

import os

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


def entetes_api():
    """En-tête X-API-Key exigé par l'API. La clé vient de la variable d'environnement API_KEY :
    elle n'est jamais écrite dans le code."""
    cle = os.environ.get("API_KEY", "")
    return {"X-API-Key": cle} if cle else {}


class CloudBackend:
    """S1 : les 82 valeurs partent vers l'API REST du Cloud (POST /predict).
    L'API renvoie {"word","conf","mass"} et renormalise sur SON vocabulaire (variable API_VOCAB).
    ATTENTION : ce vocabulaire doit être le même que le nôtre (ALLOWED ci-dessus), sinon
    la comparaison S1 / S2 est faussée."""
    name = "cloud"

    def __init__(self, url, timeout=3):
        import requests
        self.headers = entetes_api()
        self.url, self.timeout, self.requests = url.rstrip("/"), timeout, requests
        self.errors, self.down = 0, False   # robustesse : une API en panne ne doit pas arrêter la vision

    def classify(self, x):
        """Renvoie (None, None) si l'API ne répond pas. Avec FailoverBackend, le modèle local
        prend alors le relais ; sans lui, l'appelant ignore l'image (ni mot, ni dérive)."""
        try:
            r = self.requests.post(self.url + "/predict",
                                   json={"features": [float(v) for v in np.asarray(x).reshape(-1)]},
                                   headers=self.headers, timeout=self.timeout)
            if r.status_code == 401 and not self.down:
                print("[CLOUD] clé d'API refusée (401) : vérifier la variable API_KEY", flush=True)
            r.raise_for_status()
            j = r.json()
            word, conf = j["word"], float(j["conf"])
            mass = None if j.get("mass") is None else float(j["mass"])
        except (self.requests.exceptions.RequestException, ValueError, KeyError, TypeError) as e:
            self.errors += 1
            if not self.down or self.errors % 20 == 0:
                print(f"[CLOUD] API injoignable ({type(e).__name__}) : {self.errors} échec(s)", flush=True)
            self.down = True
            return None, None
        if self.down:
            print(f"[CLOUD] API de nouveau joignable après {self.errors} échec(s)", flush=True)
            self.down = False
        # même règle que LocalBackend : masse sur le vocabulaire < MIN_MASS -> pas de réponse
        if mass is not None and mass < MIN_MASS:
            return None, 0.0
        return word, conf


class FailoverBackend:
    """S1 avec repli sur S2.

    - Chaque échec de l'API est compensé tout de suite par le modèle local (aucune image perdue).
    - Après `max_echecs` échecs DE SUITE, on n'appelle plus l'API : état "repli_local".
    - Toutes les `retry_s` secondes, un essai du Cloud part dans un fil séparé, pour que
      l'image ne se fige pas si l'API ne répond pas. S'il réussit, retour à l'état "cloud".
    - on_status(dict) est appelé à chaque changement d'état (publié sur fog/status).
    Les essais ne partent que quand classify() est appelé, donc quand une main est visible.
    """

    def __init__(self, cloud, local, max_echecs=3, retry_s=10.0, on_status=None):
        self.cloud, self.local = cloud, local
        self.max_echecs, self.retry_s, self.on_status = max_echecs, retry_s, on_status
        self.repli, self.echecs = False, 0
        self._t_premier_echec = self._t_repli = self._t_essai = 0.0
        self._essai, self._essai_ok = None, False
        self.local.classify(np.zeros(82, dtype="float32"))   # préchauffage : bascule sans attente

    @property
    def name(self):
        return "repli local" if self.repli else "cloud"

    def classify(self, x):
        if self.repli:
            self._reessayer(x)
        if not self.repli:
            debut = time.monotonic()
            word, conf = self.cloud.classify(x)
            if conf is not None:
                self.echecs = 0               # un succès remet le compteur à zéro
                return word, conf
            if self.echecs == 0:
                self._t_premier_echec = debut
            self.echecs += 1
            if self.echecs >= self.max_echecs:
                self._changer(True)
        return self.local.classify(x)

    def _reessayer(self, x):
        if self._essai is not None:
            if self._essai.is_alive():
                return                        # essai en cours : on reste en local
            self._essai = None
            if self._essai_ok:
                self._changer(False)
                return
        if time.monotonic() - self._t_essai >= self.retry_s:
            self._t_essai, self._essai_ok = time.monotonic(), False
            self._essai = threading.Thread(target=self._sonder, args=(np.array(x),), daemon=True)
            self._essai.start()

    def _sonder(self, x):
        self._essai_ok = self.cloud.classify(x)[1] is not None

    def _changer(self, repli):
        now = time.monotonic()
        msg = {"ts": int(time.time() * 1000), "state": "repli_local" if repli else "cloud"}
        if repli:
            msg.update(echecs=self.echecs, delai_bascule_s=round(now - self._t_premier_echec, 2))
            self._t_repli = self._t_essai = now
        else:
            msg.update(duree_repli_s=round(now - self._t_repli, 2))
            self.echecs = 0
        self.repli = repli
        print(f"[REPLI] {msg}", flush=True)
        if self.on_status is not None:
            self.on_status(msg)
