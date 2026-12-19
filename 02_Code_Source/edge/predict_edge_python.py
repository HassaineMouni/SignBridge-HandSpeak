import joblib
import numpy as np
import pandas as pd

# 1. Chargement du modèle Edge Python et du testset
bundle = joblib.load("model_edge_py.joblib")
clf_edge = bundle["model"]
classes_27 = bundle["classes"]

df_test = pd.read_csv("testset_cv.csv")
X_100 = df_test[[f"f{i}" for i in range(82)]].values[:100].astype(np.float32)

# 2. Prédictions des 100 vecteurs (indices 0..26)
preds_idx = clf_edge.predict(X_100)
preds_lbl = [classes_27[i] for i in preds_idx]

print("Premières 20 prédictions (indices) :", list(preds_idx[:20]))
print("Premières 20 prédictions (labels)  :", preds_lbl[:20])

# 3. Sauvegarde dans edge_python_preds.txt pour comparaison avec Wokwi/ESP32
with open("edge_python_preds.txt", "w") as f:
    for i, (idx, lbl) in enumerate(zip(preds_idx, preds_lbl)):
        f.write(f"{i}: {idx} ({lbl})\n")

print("OK - edge_python_preds.txt généré (100 prédictions) !")
