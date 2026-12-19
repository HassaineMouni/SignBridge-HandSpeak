import glob
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import LabelEncoder
matches = glob.glob("/kaggle/input/**/signbridge_336classes_63.csv", recursive=True)
assert len(matches) > 0, "Fichier signbridge_336classes_63.csv introuvable dans /kaggle/input/"
CSV_PATH = matches[0]
print("Fichier trouvé :", CSV_PATH)

df = pd.read_csv(CSV_PATH)
print("Colonnes du CSV :", list(df.columns[:5]), "...", list(df.columns[-3:]))

# 2. Les 27 classes statiques du projet (0-9 et b c d f g h i k l p r u v w x y z)
CLASSES_27 = [
    "0", "1", "2", "3", "4", "5", "6", "7", "8", "9",
    "b", "c", "d", "f", "g", "h", "i", "k", "l", "p",
    "r", "u", "v", "w", "x", "y", "z"
]

df_27 = df[df["label"].astype(str).isin(CLASSES_27)].copy().reset_index(drop=True)
print(f"Échantillons trouvés pour les 27 classes : {len(df_27)} ({df_27['label'].nunique()} classes)")

# 3. Extraction des 82 caractéristiques (même logique que features.py)
def extract_82_from_63(X_63):
    X_63 = np.asarray(X_63, dtype=np.float32).reshape(-1, 63)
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

# Colonnes des 63 coordonnées (à adapter si les noms de colonnes diffèrent dans ton CSV)
feat_cols = [c for c in df_27.columns if c not in ["label", "group_id"]]
X_82 = extract_82_from_63(df_27[feat_cols].values)
y_str = df_27["label"].astype(str).values
groups = df_27["group_id"].values if "group_id" in df_27.columns else np.arange(len(df_27))

# 4. Encodage des classes (ordre alphabétique strict -> à communiquer à Ouarda)
le_27 = LabelEncoder()
le_27.fit(sorted(CLASSES_27))
y_idx = le_27.transform(y_str)

# 5. Séparation par groupe (StratifiedGroupKFold à 5 plis, pli 0 pour le test)
sgkf = StratifiedGroupKFold(n_splits=5)
train_idx, test_idx = next(sgkf.split(X_82, y_idx, groups))

X_test = X_82[test_idx]
y_test_str = y_str[test_idx]
y_test_idx = y_idx[test_idx]
groups_test = groups[test_idx]

col_names = [f"f{i}" for i in range(82)]
df_testset = pd.DataFrame(X_test, columns=col_names)
df_testset["label"] = y_test_str
df_testset["group_id"] = groups_test
df_testset.to_csv("testset_cv.csv", index=False)
print(f"OK - testset_cv.csv généré : {len(df_testset)} lignes, {df_testset['label'].nunique()} classes")

N_TEST = min(100, len(X_test))
X_h = X_test[:N_TEST].astype("float32")
y_h = y_test_idx[:N_TEST]

with open("test_data.h", "w") as f:
    f.write(f"// Genere automatiquement - {N_TEST} vecteurs de test (82 features)\n")
    f.write(f"// Ordre des classes (0..{len(le_27.classes_)-1}): {list(le_27.classes_)}\n\n")
    f.write(f"const int N_TEST = {N_TEST};\n")
    f.write("const int N_FEAT = 82;\n\n")
    f.write("const float TEST_X[N_TEST][N_FEAT] = {\n")
    for row in X_h:
        f.write("  {" + ", ".join(f"{v:.5f}f" for v in row) + "},\n")
    f.write("};\n\n")
    f.write("const int TEST_Y[N_TEST] = {" + ", ".join(map(str, y_h)) + "};\n")

