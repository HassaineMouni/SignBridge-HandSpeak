import numpy as np


def normalize_landmarks(landmarks):
    """Normalisation des 21 points MediaPipe -> vecteur 1D de 63 floats32."""
    coords = np.array([[lm.x, lm.y, lm.z] for lm in landmarks], dtype=np.float32)
    coords = coords - coords[0]  # Centrage sur le poignet (point 0)
    max_dist = np.max(np.linalg.norm(coords, axis=1))
    if max_dist > 0:
        coords = coords / max_dist
    return coords.flatten()


def extract_geometric_features(vec_63):
    """Enrichissement géométrique : 63 -> 82 caractéristiques (format 2D : N x 82)."""
    X_63 = np.asarray(vec_63, dtype=np.float32).reshape(-1, 63)
    pts = X_63.reshape(-1, 21, 3)

    tips = [4, 8, 12, 16, 20]
    pips = [2, 6, 10, 14, 18]
    mcps = [1, 5, 9, 13, 17]

    tip_wrist_dist = np.linalg.norm(pts[:, tips, :], axis=2)
    tip_mcp_dist = np.linalg.norm(pts[:, tips, :] - pts[:, mcps, :], axis=2)
    spread_dist = np.linalg.norm(pts[:, tips[1:], :] - pts[:, tips[:-1], :], axis=2)
    pip_wrist_dist = np.linalg.norm(pts[:, pips, :], axis=2) + 1e-6
    curl_ratio = tip_wrist_dist / pip_wrist_dist

    return np.hstack([X_63, tip_wrist_dist, tip_mcp_dist, spread_dist, curl_ratio]).astype(np.float32)


def features82(hand_landmarks):
    """Fonction unique : prend res.hand_landmarks[0] et renvoie un vecteur 1D de 82 floats32."""
    vec_63 = normalize_landmarks(hand_landmarks)
    return extract_geometric_features(vec_63)[0]


if __name__ == "__main__":
    # Test rapide autonome (sans webcam ni modèle)
    class DummyLandmark:
        def __init__(self, x, y, z):
            self.x, self.y, self.z = x, y, z

    dummy_lms = [DummyLandmark(i * 0.01, i * 0.02, 0.0) for i in range(21)]
    out = features82(dummy_lms)
    assert out.shape == (82,), f"Shape attendue (82,), obtenue {out.shape}"
    assert np.isfinite(out).all(), "Des valeurs NaN/Inf ont été détectées"
    print("OK - features82() testée avec succès, shape =", out.shape)
