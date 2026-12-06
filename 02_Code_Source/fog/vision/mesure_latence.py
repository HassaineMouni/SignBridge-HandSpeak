"""Mesure du temps de bout en bout du pipeline de vision (Fog), etiquette [M].

A placer dans le meme dossier que infer_and_publish.py et inference.py.
Pour chaque image ou une main est detectee, on chronometre :
  mediapipe   : retournement + conversion + hands.process
  prediction  : predict_restricted (normalisation, 82 caracteristiques, Random Forest)
  publication : appel client.publish en QoS 1 (message mis en file)
  ack         : attente de l'accuse PUBACK du broker (aller-retour reseau)
Le chronometre demarre juste APRES cap.read() : la capture par la camera n'est pas comptee.
La stabilite sur 4 images (STABLE_N) n'est pas comptee : elle ajoute 4 periodes d'image.
Les messages vont sur un topic de test (pas sur fog/word).

Usage (venv active) :  python mesure_latence.py        (100 images)
                       python mesure_latence.py 200    (200 images)
Garde une main (un signe) bien visible devant la webcam pendant toute la mesure.
"""
import csv
import json
import statistics as st
import sys
import threading
import time

import cv2
import mediapipe as mp
import paho.mqtt.client as mqtt

from infer_and_publish import predict_restricted, FLIP, BROKER, PORT

TOPIC_TEST = "m2i2a/equipe26/test/latence"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 100
WARMUP = 30  # images ignorees (chargement, premiere inference, connexion)
OUT = "latence_bout_en_bout.csv"
COLS = ["mediapipe_ms", "prediction_ms", "publication_ms", "ack_ms",
        "total_local_ms", "total_avec_ack_ms"]

# --- connexion MQTT (client_id different de vision-fog pour ne pas l'ejecter) ---
connected = threading.Event()
client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="vision-fog-latence")
client.on_connect = lambda cl, ud, fl, rc, pr=None: connected.set()
client.connect(BROKER, PORT, 60)
client.loop_start()
if not connected.wait(10):
    print("Connexion MQTT impossible (10 s). Verifie le reseau.")
    client.loop_stop()
    sys.exit(1)

hands = mp.solutions.hands.Hands(static_image_mode=False, max_num_hands=1,
                                 min_detection_confidence=0.6,
                                 min_tracking_confidence=0.5)
cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)

rows, warm, no_hand, ack_timeouts = [], 0, 0, 0
print(f"Mesure : {WARMUP} images d'echauffement puis {N} images. Montre ta main.")
while len(rows) < N:
    ok, frame = cap.read()
    t0 = time.perf_counter()
    if not ok:
        print("Lecture webcam impossible.")
        break
    if FLIP:
        frame = cv2.flip(frame, 1)
    res = hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    t1 = time.perf_counter()
    if not res.multi_hand_landmarks:
        no_hand += 1
        continue
    word, conf, _ = predict_restricted(res.multi_hand_landmarks[0].landmark, 0.0)
    t2 = time.perf_counter()
    payload = json.dumps({"ts": int(time.time() * 1000),
                          "word": word or "none", "conf": round(conf, 2)})
    info = client.publish(TOPIC_TEST, payload, qos=1)
    t3 = time.perf_counter()
    info.wait_for_publish(timeout=5)
    t4 = time.perf_counter()
    if not info.is_published():
        ack_timeouts += 1
        continue  # on ne garde pas une mesure sans accuse
    if warm < WARMUP:
        warm += 1
        continue
    rows.append([(t1 - t0) * 1e3, (t2 - t1) * 1e3, (t3 - t2) * 1e3,
                 (t4 - t3) * 1e3, (t3 - t0) * 1e3, (t4 - t0) * 1e3])
    if len(rows) % 20 == 0:
        print(f"  {len(rows)}/{N}")

cap.release()
hands.close()
client.loop_stop()
client.disconnect()

if not rows:
    print("Aucune mesure enregistree.")
    sys.exit(1)

with open(OUT, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(COLS)
    w.writerows([[round(v, 3) for v in r] for r in rows])

print(f"\n{len(rows)} mesures | images sans main ignorees : {no_hand} "
      f"| accuses perdus (>5 s) : {ack_timeouts}")
print(f"{'etape':18} {'moyenne':>9} {'ecart-type':>11} {'mediane':>9} {'p95':>9} {'max':>9}  (ms)")
for j, name in enumerate(COLS):
    col = sorted(r[j] for r in rows)
    p95 = col[int(0.95 * (len(col) - 1))]
    sd = st.stdev(col) if len(col) > 1 else 0.0
    print(f"{name:18} {st.mean(col):9.1f} {sd:11.1f} {st.median(col):9.1f} {p95:9.1f} {col[-1]:9.1f}")
print(f"\nFichier ecrit : {OUT}")
