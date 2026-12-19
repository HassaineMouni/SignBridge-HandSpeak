"""Fonction des 82 caractéristiques SignBridge (identique à l'entraînement).

Copie de normalize_landmarks / extract_geometric_features de inference.py,
SANS charger le modèle : on peut donc l'importer partout (collecte, API, banc).
Décision D1 : la version de Boulali (02_Code_Source/ia/features.py) fait foi
dès qu'elle est disponible ; elle doit donner exactement les mêmes valeurs.
"""
import numpy as np

N_FEAT = 82


def normalize_landmarks(landmarks):
    """21 points MediaPipe (objets avec .x .y .z) -> 63 floats (centré poignet, mis à l'échelle)."""
    coords = np.array([[lm.x, lm.y, lm.z] for lm in landmarks], dtype=np.float32)
    coords = coords - coords[0]
    max_dist = np.max(np.linalg.norm(coords, axis=1))
    if max_dist > 0:
        coords = coords / max_dist
    return coords.flatten()


def extract_geometric_features(vec_63):
    """63 -> 82 caractéristiques (retourne un tableau (1, 82))."""
    pts = vec_63.reshape(1, 21, 3)
    tips = [4, 8, 12, 16, 20]
    pips = [2, 6, 10, 14, 18]
    mcps = [1, 5, 9, 13, 17]
    tip_wrist_dist = np.linalg.norm(pts[:, tips, :], axis=2)
    tip_mcp_dist = np.linalg.norm(pts[:, tips, :] - pts[:, mcps, :], axis=2)
    spread_dist = np.linalg.norm(pts[:, tips[1:], :] - pts[:, tips[:-1], :], axis=2)
    pip_wrist_dist = np.linalg.norm(pts[:, pips, :], axis=2) + 1e-6
    curl_ratio = tip_wrist_dist / pip_wrist_dist
    return np.hstack([vec_63.reshape(1, 63), tip_wrist_dist, tip_mcp_dist,
                      spread_dist, curl_ratio])


def features82(landmarks):
    """Raccourci : landmarks MediaPipe -> vecteur float32 de 82 valeurs (1-D)."""
    f = extract_geometric_features(normalize_landmarks(landmarks))
    return f.astype("float32").reshape(-1)
