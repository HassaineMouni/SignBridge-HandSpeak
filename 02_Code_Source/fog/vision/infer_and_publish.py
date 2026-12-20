"""Vision au Fog : webcam -> MediaPipe -> 82 caractéristiques -> classification -> MQTT (fog/word).

Jalon 3 : le classifieur est choisi avec --backend local|cloud (même interface classify(x)).
Le mode edge n'est pas lancé d'ici : il est mesuré à partir des messages edge/word de l'ESP32.

Exemples :
    python infer_and_publish.py --dry-run                                  # local, sans MQTT
    python infer_and_publish.py --backend cloud --url http://IP:8000       # classification par l'API
    python infer_and_publish.py --drift --baseline 0.60                    # + détection de dérive
"""
import argparse, json, os, time
from collections import deque

import cv2
import mediapipe as mp
import paho.mqtt.client as mqtt

from backends import LocalBackend, CloudBackend
from features import features82
from monitor import DriftMonitor, publish_drift

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BROKER, PORT = "broker.hivemq.com", 1883
TOPIC = "m2i2a/equipe26/fog/word"
STABLE_N = 4        # même résultat sur 4 images de suite
COOLDOWN_S = 2.0    # évite de republier le même mot en boucle
THRESHOLD = 0.40    # confiance minimale (sur le vocabulaire restreint)
FLIP = True         # miroir horizontal, webcam uniquement

BACKEND = None      # défini par init_backend()


def init_backend(kind="local", model=None, url=None):
    global BACKEND
    if kind == "cloud":
        BACKEND = CloudBackend(url)
    else:
        BACKEND = LocalBackend(model or os.path.join(BASE_DIR, "model_optimise.joblib"))
    return BACKEND


def predict_restricted(landmarks, thr=THRESHOLD):
    """Compatibilité avec eval_webcam.py : renvoie (label, confiance, 0.0)."""
    if BACKEND is None:
        init_backend("local")
    word, conf = BACKEND.classify(features82(landmarks))
    if conf is None:   # API cloud injoignable
        return None, 0.0, 0.0
    return (word if (word is not None and conf >= thr) else None), conf, 0.0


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


def run_webcam(c, dm=None, calib_s=0):
    hands = mp.solutions.hands.Hands(static_image_mode=False, max_num_hands=1,
                                     min_detection_confidence=0.6,
                                     min_tracking_confidence=0.5)
    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    hist = deque(maxlen=STABLE_N)
    last_word, last_t = None, 0.0
    confs, t_start = [], time.time()
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if FLIP:
            frame = cv2.flip(frame, 1)
        res = hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        word, conf = None, 0.0
        if res.multi_hand_landmarks:
            lm = res.multi_hand_landmarks[0]
            raw, conf = BACKEND.classify(features82(lm.landmark))
            api_ok = conf is not None      # None = API cloud injoignable : image ignorée
            if not api_ok:
                raw, conf = None, 0.0
            word = raw if (raw is not None and conf >= THRESHOLD) else None
            if api_ok:
                confs.append(conf)
                if dm is not None:
                    m = dm.update(conf)
                    if m:
                        publish_drift(c, m)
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
        etat = " [DERIVE]" if (dm is not None and dm.drift) else ""
        cv2.putText(frame, f"{BACKEND.name}: {word} {conf:.2f}{etat}", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255) if etat else (0, 255, 0), 2)
        cv2.imshow("SignBridge vision (q = quitter)", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break
        if calib_s and time.time() - t_start >= calib_s:
            break
    cap.release(); cv2.destroyAllWindows()
    if calib_s and confs:
        import statistics as st
        print(f"\nConfiance moyenne EN DIRECT [M] sur {len(confs)} images avec main ({calib_s} s) : "
              f"{st.mean(confs):.3f} (écart-type {st.pstdev(confs):.3f})")
        print("-> à utiliser comme --baseline si les conditions de la démo sont celles-ci.")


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
    raw, conf = BACKEND.classify(features82(res.multi_hand_landmarks[0].landmark))
    if conf is None:
        raise SystemExit("API cloud injoignable")
    word = raw if (raw is not None and conf >= THRESHOLD) else None
    print("Prédiction :", word, round(conf, 2), f"({BACKEND.name})")
    if word:
        publish(c, word, conf)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", help="tester sur une image au lieu de la webcam")
    ap.add_argument("--dry-run", action="store_true", help="afficher le JSON sans MQTT")
    ap.add_argument("--backend", choices=["local", "cloud"], default="local")
    ap.add_argument("--model", help="chemin du .joblib (local)")
    ap.add_argument("--url", help="adresse de l'API (cloud), ex. http://192.168.1.20:8000")
    ap.add_argument("--drift", action="store_true", help="activer le détecteur de dérive (fog/drift)")
    ap.add_argument("--baseline", type=float, help="confiance moyenne de référence (monitor.py --calibrate)")
    ap.add_argument("--calibrate-live", type=int, metavar="SECONDES",
                    help="mesurer la confiance moyenne en direct pendant N secondes (signe normalement), puis quitter")
    a = ap.parse_args()
    if a.backend == "cloud" and not a.url:
        ap.error("--backend cloud demande --url")
    if a.drift and a.baseline is None:
        ap.error("--drift demande --baseline")
    init_backend(a.backend, a.model, a.url)
    dm = DriftMonitor(a.baseline) if a.drift else None
    client = make_client(a.dry_run or bool(a.calibrate_live))
    run_image(client, a.image) if a.image else run_webcam(client, dm, a.calibrate_live or 0)
    if client:
        time.sleep(1); client.loop_stop(); client.disconnect()
