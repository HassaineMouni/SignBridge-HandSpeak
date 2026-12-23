import os
import sys
import json
import time
import joblib
import numpy as np
import pandas as pd
from pathlib import Path
from types import SimpleNamespace
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import accuracy_score, f1_score
from micromlgen import port


CLASSES_24 = sorted(list("01345789") + list("bcdfghiklpruvwxy"))
assert len(CLASSES_24) == 24, f"Attendu 24 classes, trouvé {len(CLASSES_24)}"

IS_KAGGLE = Path("/kaggle/input").exists()

if IS_KAGGLE:
    INPUT_ROOT = Path("/kaggle/input")
    DATA_CSV = next(INPUT_ROOT.rglob("signbridge_336classes_63.csv"))
    WEBCAM_CSV = next(INPUT_ROOT.rglob("testset_webcam.csv"), None)
    FEATURES_PY = next(INPUT_ROOT.rglob("features.py"))
    sys.path.insert(0, str(FEATURES_PY.parent))
    OUT_IA = Path("/kaggle/working/ia")
    OUT_EDGE = Path("/kaggle/working/edge")
else:
    DATA_CSV = Path("04_Donnees/signbridge_336classes_63.csv")
    WEBCAM_CSV = Path("04_Donnees/testset_webcam.csv")
    OUT_IA = Path("02_Code_Source/ia")
    OUT_EDGE = Path("02_Code_Source/edge")
    sys.path.insert(0, str(OUT_IA.resolve()))

OUT_IA.mkdir(parents=True, exist_ok=True)
OUT_EDGE.mkdir(parents=True, exist_ok=True)

from features import features82


def to_features_82(X_raw):
    """Convertit un tableau (N, 63) en (N, 82) via features82 de features.py."""
    return np.array([
        features82([SimpleNamespace(x=p[0], y=p[1], z=p[2]) for p in row.reshape(21, 3)])
        for row in X_raw
    ], dtype=np.float32)


def load_dataset_24():
    """Charge le jeu d'entraînement filtré sur les 24 classes de la démonstration."""
    df = pd.read_csv(DATA_CSV)
    label_col = next(c for c in ["label", "class", "classe"] if c in df.columns)
    group_col = next((c for c in ["group_id", "signer", "signeur", "group"] if c in df.columns), None)

    df[label_col] = df[label_col].astype(str).str.lower().str.strip()
    df = df[df[label_col].isin(CLASSES_24)].copy()

    # On garde uniquement les colonnes numériques comme features
    exclude = {label_col}
    if group_col:
        exclude.add(group_col)
    feat_cols = [c for c in df.select_dtypes(include=[np.number]).columns if c not in exclude]

    X = df[feat_cols].values.astype(np.float32)
    if X.shape[1] == 63:
        print("Extraction des 82 features depuis les 63 coordonnées...")
        X = to_features_82(X)

    y_str = df[label_col].values
    groups = df[group_col].values if group_col else np.arange(len(df))
    print(f"Jeu d'entraînement 24 classes : X={X.shape}, classes={len(np.unique(y_str))}")
    return X, y_str, groups


def main():
    print(f"DATA_CSV   : {DATA_CSV}")
    print(f"WEBCAM_CSV : {WEBCAM_CSV}")

    X, y_str, groups = load_dataset_24()
    le = LabelEncoder().fit(CLASSES_24)
    y = le.transform(y_str)

    print("\n--- Validation croisée 5 plis : Random Forest 24 classes ---")
    sgkf = StratifiedGroupKFold(n_splits=5)
    accs, f1s = [], []

    for fold, (tr, va) in enumerate(sgkf.split(X, y, groups), 1):
        clf = RandomForestClassifier(
            n_estimators=250,
            min_samples_leaf=2,
            max_features="sqrt",
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        )
        clf.fit(X[tr], y[tr])
        pred = clf.predict(X[va])
        accs.append(accuracy_score(y[va], pred))
        f1s.append(f1_score(y[va], pred, average="macro"))
        print(f"  Pli {fold} : Top-1={accs[-1]*100:.2f}% | F1={f1s[-1]:.4f}")

    print(f"MOYENNE CV (24 cl.) : Top-1={np.mean(accs)*100:.2f}% | F1={np.mean(f1s):.4f}")

    rf_24 = RandomForestClassifier(
        n_estimators=250,
        min_samples_leaf=2,
        max_features="sqrt",
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )
    rf_24.fit(X, y)


    t_calls = []
    for i in range(min(200, len(X))):
        t0 = time.perf_counter()
        rf_24.predict_proba(X[i:i+1])
        t_calls.append((time.perf_counter() - t0) * 1000)
    med_ms = float(np.median(t_calls))

    model_24_path = OUT_IA / "model_24.joblib"
    joblib.dump({"model": rf_24, "le": le, "classes": CLASSES_24}, model_24_path, compress=3)
    size_mb = os.path.getsize(model_24_path) / (1024 * 1024)
    print(f"Sauvegardé : {model_24_path} ({size_mb:.2f} Mo) | Médiane prédiction : {med_ms:.2f} ms")

    classes_json = OUT_IA / "classes_24.json"
    classes_json.write_text(json.dumps(CLASSES_24, indent=2), encoding="utf-8")
    print(f"Sauvegardé : {classes_json}")


    print("\n--- Entraînement & export Edge (5 arbres, max_depth=8) ---")
    rf_edge = RandomForestClassifier(
        n_estimators=5,
        max_depth=8,
        random_state=42,
    )
    rf_edge.fit(X, y)

    edge_h_path = OUT_EDGE / "model_edge_24.h"
    edge_h_path.write_text(port(rf_edge), encoding="utf-8")
    edge_kb = os.path.getsize(edge_h_path) / 1024
    print(f"Sauvegardé : {edge_h_path} ({edge_kb:.1f} Ko)")

    n_test = min(100, len(X))
    rng = np.random.default_rng(42)
    idx_100 = rng.choice(len(X), size=n_test, replace=False)
    X_100 = X[idx_100].astype(np.float32)
    y_100_true = y[idx_100]
    y_100_pred = rf_edge.predict(X_100)

    test_h_path = OUT_EDGE / "test_data_24.h"
    with open(test_h_path, "w", encoding="utf-8") as f:
        f.write(f"const int N_TEST = {n_test};\n")
        f.write(f"const int N_FEAT = {X_100.shape[1]};\n")
        f.write("const float TEST_X[N_TEST][N_FEAT] = {\n")
        for row in X_100:
            f.write("  {" + ", ".join(f"{v:.5f}f" for v in row) + "},\n")
        f.write("};\n")
        f.write("const int TEST_Y[N_TEST] = {" + ", ".join(map(str, y_100_true)) + "};\n")

    preds_txt = OUT_EDGE / "edge_python_preds_24.txt"
    preds_txt.write_text("\n".join(map(str, y_100_pred)) + "\n", encoding="utf-8")
    print(f"Sauvegardé : {test_h_path} & {preds_txt}")

    if WEBCAM_CSV is not None and Path(WEBCAM_CSV).exists():
        print(f"\n--- Évaluation comparative sur {Path(WEBCAM_CSV).name} ---")
        wdf = pd.read_csv(WEBCAM_CSV)
        wl_col = next(c for c in ["label", "class", "classe"] if c in wdf.columns)
        wdf[wl_col] = wdf[wl_col].astype(str).str.lower().str.strip()
        wdf = wdf[wdf[wl_col].isin(CLASSES_24)].copy()

        w_feats = [c for c in wdf.select_dtypes(include=[np.number]).columns if c != wl_col]
        Xw = wdf[w_feats].values.astype(np.float32)
        if Xw.shape[1] == 63:
            Xw = to_features_82(Xw)

        yw = le.transform(wdf[wl_col].values)
        p_fog = rf_24.predict(Xw)
        p_edge = rf_edge.predict(Xw)

        print(f"  Échantillons évalués  : {len(yw)} essais, 24 classes")
        print(f"  model_24.joblib (Fog) : Acc={accuracy_score(yw, p_fog)*100:.2f}% | F1={f1_score(yw, p_fog, average='macro'):.4f}")
        print(f"  model_edge_24.h (Edge): Acc={accuracy_score(yw, p_edge)*100:.2f}% | F1={f1_score(yw, p_edge, average='macro'):.4f}")
    else:
        print("\n[Info] testset_webcam.csv introuvable : comparaison webcam ignorée.")


if __name__ == "__main__":
    main()
