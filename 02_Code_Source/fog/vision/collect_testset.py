"""Collecte du jeu de test webcam multi-signeurs (Jalon 3, tâche SEFSAF).

Usage :
    python collect_testset.py --signer S1            # enregistre pour le signeur S1
    python collect_testset.py --stats                # comptes par signeur / classe

Chaque signeur fait 27 classes x 10 échantillons = 270 lignes (6 signeurs = 1 620).
Le CSV contient les 82 caractéristiques (f0..f81), la classe et l'identifiant ANONYME
du signeur (S1, S2, ...). Aucune image n'est enregistrée.

Touches : ESPACE = enregistrer, B = annuler le dernier, N = passer à la classe suivante,
          Q = quitter (les lignes déjà validées restent dans le fichier).
Reprise : relancer avec le même --signer ; les classes déjà complètes sont sautées.
"""
import argparse
import csv
import os
import re
import sys
from collections import Counter

from features import N_FEAT, features82

CLASSES = list("0123456789") + list("bcdfghiklpruvwxy")   # 26 classes statiques (z exclu : geste dynamique)
PER_CLASS = 10
FLIP = True            # même réglage que infer_and_publish.py (miroir webcam)
OUT = "testset_webcam.csv"
REF_DIR = "signes_ref"   # dossier d'images de référence : 0.jpg, 1.png, b.jpg, ... (une par classe)

# Aide-mémoire (ASL, indicatif : en cas de doute, l'image du dataset fait foi)
HINTS = {
    "0": "forme de O", "1": "index leve", "2": "index + majeur", "3": "pouce + index + majeur",
    "4": "4 doigts leves, pouce replie", "5": "main ouverte",
    "6": "pouce touche l'auriculaire", "7": "pouce touche l'annulaire",
    "8": "pouce touche le majeur", "9": "pouce touche l'index",
}
HEADER = [f"f{i}" for i in range(N_FEAT)] + ["classe", "signer_id"]


def read_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf8") as f:
        return list(csv.DictReader(f))


def counts_for(path, signer):
    c = Counter(r["classe"] for r in read_rows(path) if r["signer_id"] == signer)
    return c


def append_row(path, feats, classe, signer):
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(HEADER)
        w.writerow([f"{v:.6f}" for v in feats] + [classe, signer])


def remove_last(path, signer, classe):
    """Supprime la dernière ligne (signer, classe) du fichier."""
    rows = read_rows(path)
    for i in range(len(rows) - 1, -1, -1):
        if rows[i]["signer_id"] == signer and rows[i]["classe"] == classe:
            del rows[i]
            break
    with open(path, "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=HEADER)
        w.writeheader()
        w.writerows(rows)


def load_refs():
    """Charge les images de référence trouvées dans REF_DIR (dict classe -> image)."""
    import cv2
    refs = {}
    for k in CLASSES:
        for ext in ("png", "jpg", "jpeg"):
            f = os.path.join(REF_DIR, f"{k}.{ext}")
            if os.path.exists(f):
                img = cv2.imread(f)
                if img is not None:
                    h = 220
                    refs[k] = cv2.resize(img, (int(img.shape[1] * h / img.shape[0]), h))
                break
    return refs


def overlay_ref(frame, img):
    """Colle l'image de référence en haut à droite de la fenêtre."""
    h, w = img.shape[:2]
    H, W = frame.shape[:2]
    if w + 10 < W and h + 100 < H:
        frame[90:90 + h, W - w - 10:W - 10] = img


def make_predictor(model_path):
    """Charge model_optimise.joblib et renvoie f(feats82) -> (label, conf, masse).
    Même logique que predict_restricted (infer_and_publish.py), sans seuil."""
    import joblib
    import numpy as np
    b = joblib.load(model_path)
    clf, le = b["model"], b["label_encoder"]
    idx = [i for i, c in enumerate(le.classes_) if c in set(CLASSES)]

    def predict(feats):
        p = clf.predict_proba(feats.reshape(1, -1))[0]
        q = np.zeros_like(p)
        q[idx] = p[idx]
        mass = float(q.sum())
        if mass <= 0:
            return None, 0.0, 0.0
        q /= mass
        i = int(q.argmax())
        return str(le.classes_[i]), float(q[i]), mass
    return predict


def stats(path):
    rows = read_rows(path)
    if not rows:
        print("Fichier vide ou absent :", path)
        return
    signers = sorted({r["signer_id"] for r in rows})
    print(f"{len(rows)} lignes, {len(signers)} signeur(s) : {', '.join(signers)}")
    for s in signers:
        c = Counter(r["classe"] for r in rows if r["signer_id"] == s)
        manque = [k for k in CLASSES if c[k] < PER_CLASS]
        print(f"  {s} : {sum(c.values())} lignes"
              + (f" | incomplet : {', '.join(f'{k}({c[k]})' for k in manque)}" if manque else " | complet"))
    total = Counter(r["classe"] for r in rows)
    print("Par classe :", ", ".join(f"{k}={total[k]}" for k in CLASSES))


def collect(signer, path, model_path=None):
    import cv2                      # imports tardifs : --stats marche sans webcam
    import mediapipe as mp
    done = counts_for(path, signer)
    todo = [k for k in CLASSES if done[k] < PER_CLASS]
    if not todo:
        print(f"{signer} a déjà terminé les {len(CLASSES)} classes.")
        return
    hands = mp.solutions.hands.Hands(static_image_mode=False, max_num_hands=1,
                                     min_detection_confidence=0.6,
                                     min_tracking_confidence=0.5)
    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW if sys.platform == "win32" else 0)
    predict = make_predictor(model_path) if model_path else None
    refs = load_refs()
    if not refs:
        print(f"Aucune image dans '{REF_DIR}/' : mets-y une image par signe (0.jpg, 1.jpg, b.jpg...).")
    stop = False
    for classe in todo:
        n = done[classe]
        while n < PER_CLASS and not stop:
            ok, frame = cap.read()
            if not ok:
                stop = True
                break
            if FLIP:
                frame = cv2.flip(frame, 1)
            res = hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            lm = res.multi_hand_landmarks[0] if res.multi_hand_landmarks else None
            if lm is not None:
                mp.solutions.drawing_utils.draw_landmarks(
                    frame, lm, mp.solutions.hands.HAND_CONNECTIONS)
            if classe in refs:
                overlay_ref(frame, refs[classe])
            cv2.putText(frame, classe.upper(), (10, 170), cv2.FONT_HERSHEY_SIMPLEX, 3.5, (0, 0, 255), 6)
            if classe in HINTS:
                cv2.putText(frame, HINTS[classe], (10, 205), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
            if predict is not None and lm is not None:
                lab, conf, _ = predict(features82(lm.landmark))
                ok_ = lab == classe
                cv2.putText(frame, f"modele voit : {lab}  {conf:.2f}", (10, 240),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 160, 0) if ok_ else (0, 0, 255), 2)
            etat = "main OK" if lm is not None else "AUCUNE MAIN"
            cv2.putText(frame, f"{signer}  signe: {classe}  {n}/{PER_CLASS}  ({etat})",
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cv2.putText(frame, "ESPACE=valider  B=annuler  N=passer  Q=quitter",
                        (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 0), 2)
            cv2.imshow("collecte testset", frame)
            k = cv2.waitKey(1) & 0xFF
            if k == ord(" ") and lm is not None:
                append_row(path, features82(lm.landmark), classe, signer)
                n += 1
            elif k == ord("b") and n > done[classe]:
                remove_last(path, signer, classe)
                n -= 1
            elif k == ord("n"):
                break
            elif k == ord("q"):
                stop = True
        if stop:
            break
    cap.release()
    cv2.destroyAllWindows()
    print()
    stats(path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--signer", help="identifiant anonyme du signeur (S1, S2, ...)")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--model", help="(optionnel) model_optimise.joblib : affiche ce que le modèle voit, "
                    "à titre d'aide ; la classe enregistrée reste TOUJOURS celle demandée")
    ap.add_argument("--stats", action="store_true", help="afficher les comptes et quitter")
    a = ap.parse_args()
    if a.stats:
        stats(a.out)
    elif a.signer and re.fullmatch(r"S\d+", a.signer):
        collect(a.signer, a.out, a.model)
    else:
        ap.error("donne --signer S1 (forme S<numéro>, anonyme) ou --stats")
