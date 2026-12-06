import argparse, json, time
from collections import deque

import cv2
import numpy as np
import mediapipe as mp
import paho.mqtt.client as mqtt

from inference import clf, le, normalize_landmarks, extract_geometric_features

BROKER, PORT = "broker.hivemq.com", 1883
TOPIC = "m2i2a/equipe26/fog/word"
STABLE_N = 4        # même résultat sur 4 images de suite
COOLDOWN_S = 2.0    # évite de republier le même mot en boucle
THRESHOLD = 0.40    # confiance minimale (sur le vocabulaire restreint)
MIN_MASS = 0.10     # part minimale de probabilité sur le vocabulaire autorisé
FLIP = True         # miroir horizontal, webcam uniquement

# Vocabulaire de la démo : chiffres + lettres statiques (pas de mots)
ALLOWED = set(list("0123456789") + list("bcdfghiklpruvwxyz"))
ALLOWED_IDX = [i for i, c in enumerate(le.classes_) if c in ALLOWED]

def predict_restricted(landmarks, thr=THRESHOLD):
    """Renvoie (label, confiance, masse) en ne gardant que les classes autorisées."""
    f = extract_geometric_features(normalize_landmarks(landmarks))
    p = clf.predict_proba(f)[0]
    q = np.zeros_like(p)
    q[ALLOWED_IDX] = p[ALLOWED_IDX]
    mass = float(q.sum())
    if mass < MIN_MASS:
        return None, 0.0, mass
    q /= mass
    i = int(q.argmax())
    conf = float(q[i])
    return (le.classes_[i] if conf >= thr else None), conf, mass

def make_client(dry_run):
    if dry_run:
        return None
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="vision-fog")
    c.on_connect = lambda cl, ud, fl, rc, pr=None: print("MQTT connecté :", rc)
    c.connect(BROKER, PORT, 60)
    c.loop_start()
    return c

def publish(c, word, conf):
    msg = {"ts": int(time.time() * 1000), "word": word, "conf": round(conf, 2)}
    payload = json.dumps(msg)
    print("->", TOPIC, payload)
    if c is not None:
        c.publish(TOPIC, payload, qos=1)

def run_webcam(c):
    hands = mp.solutions.hands.Hands(static_image_mode=False, max_num_hands=1,
                                     min_detection_confidence=0.6,
                                     min_tracking_confidence=0.5)
    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    hist = deque(maxlen=STABLE_N)
    last_word, last_t = None, 0.0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if FLIP:
            frame = cv2.flip(frame, 1)
        res = hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        word, conf, mass = None, 0.0, 0.0
        if res.multi_hand_landmarks:
            lm = res.multi_hand_landmarks[0]
            word, conf, mass = predict_restricted(lm.landmark)
            mp.solutions.drawing_utils.draw_landmarks(
                frame, lm, mp.solutions.hands.HAND_CONNECTIONS)
        else:
            hist.clear(); last_word = None
        hist.append(word)
        if len(hist) == STABLE_N and word and all(h == word for h in hist):
            now = time.time()
            if word != last_word or now - last_t > COOLDOWN_S:
                publish(c, word, conf)
                last_word, last_t = word, now
        cv2.putText(frame, f"{word} {conf:.2f} (masse {mass:.2f})", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        cv2.imshow("SignBridge vision (q = quitter)", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break
    cap.release(); cv2.destroyAllWindows()

def run_image(c, path):
    hands = mp.solutions.hands.Hands(static_image_mode=True, max_num_hands=1)
    img = cv2.imread(path)
    if img is None:
        print("Image introuvable :", path)
        return
    # pas de miroir : une image du dataset n'est pas une image de webcam
    res = hands.process(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    if not res.multi_hand_landmarks:
        print("Aucune main détectée"); return
    word, conf, mass = predict_restricted(res.multi_hand_landmarks[0].landmark)
    print("Prédiction :", word, round(conf, 2), "masse", round(mass, 2))
    if word:
        publish(c, word, conf)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", help="tester sur une image au lieu de la webcam")
    ap.add_argument("--dry-run", action="store_true", help="afficher le JSON sans MQTT")
    a = ap.parse_args()
    client = make_client(a.dry_run)
    run_image(client, a.image) if a.image else run_webcam(client)
    if client:
        time.sleep(1); client.loop_stop(); client.disconnect()