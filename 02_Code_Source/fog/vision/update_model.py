"""Mise à jour du modèle à distance (tâche 2).

Compare l'empreinte annoncée par GET /modele/latest à celle du fichier local. Si elle diffère :
téléchargement dans un fichier temporaire, vérification, remplacement atomique, rechargement.
En cas d'échec, l'ancien modèle reste en service.

Vérification unique :   python update_model.py --url http://127.0.0.1:8000 --model modele_fog.joblib
Pendant la vision    :   python infer_and_publish.py ... --model modele_fog.joblib --update-url http://127.0.0.1:8000

ATTENTION : charger un fichier joblib exécute du code. N'utiliser que l'API de l'équipe ;
l'empreinte détecte un fichier abîmé, pas un serveur malveillant.
"""
import argparse
import hashlib
import os
import threading
import time

import numpy as np
import requests

from backends import LocalBackend, entetes_api


def empreinte(chemin):
    """Même calcul que l'API : 12 premiers caractères du SHA-256 du fichier."""
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:12]


def mettre_a_jour(url, chemin, timeout=5):
    """Renvoie None si le fichier est à jour, sinon (version, nouveau LocalBackend)."""
    url = url.rstrip("/")
    r = requests.get(url + "/modele/latest", timeout=timeout)
    r.raise_for_status()
    version = r.json()["version"]
    if os.path.exists(chemin) and empreinte(chemin) == version:
        return None
    print(f"[MAJ] nouvelle version {version} : téléchargement", flush=True)
    r = requests.get(url + "/modele/download", headers=entetes_api(), timeout=60)
    r.raise_for_status()
    tmp = chemin + ".new"
    try:
        with open(tmp, "wb") as f:
            f.write(r.content)
        if empreinte(tmp) != version:
            raise ValueError("empreinte du fichier reçu différente de la version annoncée")
        backend = LocalBackend(tmp)                        # doit se charger...
        backend.classify(np.zeros(82, dtype="float32"))    # ...et accepter 82 valeurs
        os.replace(tmp, chemin)                            # remplacement atomique
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return version, backend


class Surveillant:
    """Vérifie toutes les `periode` secondes dans un fil séparé (la vidéo ne s'arrête pas)."""

    def __init__(self, url, chemin, periode=10.0):
        self.url, self.chemin, self.periode = url, chemin, periode
        self._pret, self._erreur = None, None
        threading.Thread(target=self._boucle, daemon=True).start()

    def _boucle(self):
        while True:
            try:
                res = mettre_a_jour(self.url, self.chemin)
                if res:
                    self._pret = res
                self._erreur = None
            except Exception as e:      # une mise à jour ratée ne doit jamais arrêter la vision
                msg = f"{type(e).__name__}: {e}"
                if msg != self._erreur:
                    print(f"[MAJ] impossible, ancien modèle conservé ({msg})", flush=True)
                self._erreur = msg
            time.sleep(self.periode)

    def nouveau(self):
        """Renvoie (version, backend) une seule fois quand un nouveau modèle est prêt, sinon None."""
        res, self._pret = self._pret, None
        return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--model", required=True)
    a = ap.parse_args()
    res = mettre_a_jour(a.url, a.model)
    print(f"[MAJ] version installée : {res[0]}" if res else f"[MAJ] déjà à jour ({empreinte(a.model)})")
