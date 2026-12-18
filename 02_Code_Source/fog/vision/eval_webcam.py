import csv, time, cv2, mediapipe as mp
from infer_and_publish import predict_restricted
from infer_and_publish import FLIP


TARGETS = ["5", "3", "y", "l", "i", "b"]
TRIALS = 10
signer = input("Qui signe ? ")

hands = mp.solutions.hands.Hands(static_image_mode=False, max_num_hands=1,
                                 min_detection_confidence=0.6,
                                 min_tracking_confidence=0.5)
cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
rows, times, stop = [], [], False

for target in TARGETS:
    n = 0
    while n < TRIALS and not stop:
        ok, frame = cap.read()
        if not ok:
            stop = True; break
        if FLIP:
            frame = cv2.flip(frame, 1)
        res = hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        pred, conf = None, 0.0
        if res.multi_hand_landmarks:
            lm = res.multi_hand_landmarks[0]
            t0 = time.perf_counter()
            pred, conf, _ = predict_restricted(lm.landmark, 0.0)
            times.append((time.perf_counter() - t0) * 1000)
            mp.solutions.drawing_utils.draw_landmarks(
                frame, lm, mp.solutions.hands.HAND_CONNECTIONS)
        cv2.putText(frame, f"Fais: {target}  essai {n+1}/{TRIALS}  vu: {pred} {conf:.2f}",
                    (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.putText(frame, "ESPACE = valider, q = quitter", (10, 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
        cv2.imshow("eval", frame)
        k = cv2.waitKey(1) & 0xFF
        if k == ord(" ") and pred is not None:
            rows.append((signer, target, pred, round(conf, 2))); n += 1
        elif k == ord("q"):
            stop = True
    if stop:
        break
cap.release(); cv2.destroyAllWindows()

with open("eval_webcam.csv", "a", newline="") as f:
    csv.writer(f).writerows(rows)

print("\nSigne  | bien reconnus / essais")
for t in TARGETS:
    r = [x for x in rows if x[1] == t]
    if r:
        print(f"{t:6} | {sum(x[1] == x[2] for x in r)}/{len(r)}")
tot = sum(x[1] == x[2] for x in rows)
print(f"\nTotal : {tot}/{len(rows)} = {100 * tot / max(len(rows), 1):.0f}%")
if times:
    print(f"Temps moyen de prédiction : {sum(times) / len(times):.1f} ms")