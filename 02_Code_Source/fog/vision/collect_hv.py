"""Collecte des signes HORS vocabulaire (tâche 3), avec le même outil que le jeu de test.

Usage :  python collect_hv.py --signer S1
         python collect_hv.py --stats
Écrit dans testset_hv.csv (le jeu principal testset_webcam.csv n'est pas modifié).
Touches : ESPACE = enregistrer, B = annuler, N = signe suivant, Q = quitter.

Choix des 10 formes : a e m n q s t (lettres ASL que le modèle n'a jamais apprises) et trois
gestes courants (ily, cornes, pouce_bas). On écarte o, 2 et 6 : en ASL leur forme est la même
que celle de 0, v et w, qui sont dans le vocabulaire.
"""
import argparse
import re

import collect_testset as ct

ct.CLASSES = ["a", "e", "m", "n", "q", "s", "t", "ily", "cornes", "pouce_bas"]
ct.HINTS = {
    "a": "poing ferme, pouce colle sur le cote",
    "e": "bouts des doigts replies, poses sur le pouce",
    "m": "pouce glisse sous 3 doigts",
    "n": "pouce glisse sous 2 doigts",
    "q": "pouce + index vers le BAS",
    "s": "poing ferme, pouce DEVANT les doigts",
    "t": "pouce entre index et majeur",
    "ily": "pouce + index + auriculaire leves",
    "cornes": "index + auriculaire leves, pouce replie",
    "pouce_bas": "pouce vers le bas, autres doigts fermes",
}
OUT = "testset_hv.csv"

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--signer", help="identifiant anonyme (S1, S2, S3)")
    ap.add_argument("--stats", action="store_true")
    a = ap.parse_args()
    if a.stats:
        ct.stats(OUT)
    elif a.signer and re.fullmatch(r"S\d+", a.signer):
        ct.collect(a.signer, OUT)   # sans --model : le signeur n'est pas influencé par la prédiction
    else:
        ap.error("donne --signer S1 ou --stats")
