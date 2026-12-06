import os
import joblib
import numpy as np

# Chemin automatique vers le modèle situé dans le même dossier que ce fichier
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "model_optimise.joblib")

bundle = joblib.load(MODEL_PATH)
clf = bundle["model"]
le = bundle["label_encoder"]

def normalize_landmarks(landmarks):
    """Normalisation des 21 points MediaPipe -> 63 floats."""
    coords = np.array([[lm.x, lm.y, lm.z] for lm in landmarks], dtype=np.float32)
    coords = coords - coords[0]  # Centrage sur le poignet (point 0)
    max_dist = np.max(np.linalg.norm(coords, axis=1))
    if max_dist > 0:
        coords = coords / max_dist
    return coords.flatten()

def extract_geometric_features(vec_63):
    """Enrichissement géométrique : 63 -> 82 features."""
    X_63 = vec_63.reshape(1, 63)
    pts = X_63.reshape(1, 21, 3)
    tips = [4, 8, 12, 16, 20]
    pips = [2, 6, 10, 14, 18]
    mcps = [1, 5, 9, 13, 17]
    
    tip_wrist_dist = np.linalg.norm(pts[:, tips, :], axis=2)
    tip_mcp_dist = np.linalg.norm(pts[:, tips, :] - pts[:, mcps, :], axis=2)
    spread_dist = np.linalg.norm(pts[:, tips[1:], :] - pts[:, tips[:-1], :], axis=2)
    pip_wrist_dist = np.linalg.norm(pts[:, pips, :], axis=2) + 1e-6
    curl_ratio = tip_wrist_dist / pip_wrist_dist
    
    return np.hstack([X_63, tip_wrist_dist, tip_mcp_dist, spread_dist, curl_ratio])

def predict_sign(hand_landmarks, confidence_threshold=0.45):
    """Prend res.hand_landmarks[0] et renvoie (label_prédit, probabilité)."""
    vec_63 = normalize_landmarks(hand_landmarks)
    features_82 = extract_geometric_features(vec_63)
    
    probas = clf.predict_proba(features_82)[0]
    best_idx = int(np.argmax(probas))
    confidence = float(probas[best_idx])
    
    if confidence < confidence_threshold:
        return None, confidence
        
    label = le.inverse_transform([best_idx])[0]
    return label, confidence
