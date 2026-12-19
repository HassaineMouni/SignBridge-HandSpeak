import os
import joblib
import numpy as np
from features import features82

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "model_optimise.joblib")

bundle = joblib.load(MODEL_PATH)
clf = bundle["model"]
le = bundle["label_encoder"]


def predict_sign(hand_landmarks, confidence_threshold=0.45):
    """Prend res.hand_landmarks[0] et renvoie (label_prédit, probabilité)."""
    feat_82 = features82(hand_landmarks).reshape(1, -1)

    probas = clf.predict_proba(feat_82)[0]
    best_idx = int(np.argmax(probas))
    confidence = float(probas[best_idx])

    if confidence < confidence_threshold:
        return None, confidence

    label = le.inverse_transform([best_idx])[0]
    return label, confidence
