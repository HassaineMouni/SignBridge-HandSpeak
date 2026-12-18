import hashlib
import os

import joblib
import numpy as np
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

MODEL_PATH = os.environ.get("MODEL_PATH", "model_optimise.joblib")
API_VOCAB = os.environ.get("API_VOCAB", "27")
VOCAB27 = set(list("0123456789") + list("bcdfghiklpruvwxyz"))

bundle = joblib.load(MODEL_PATH)
model = bundle["model"]
encoder = bundle["label_encoder"]
names = [str(n) for n in encoder.inverse_transform(model.classes_)]
if API_VOCAB == "all":
    mask = np.ones(len(names), dtype=bool)
else:
    mask = np.array([n in VOCAB27 for n in names])

with open(MODEL_PATH, "rb") as f:
    MODEL_HASH = hashlib.sha256(f.read()).hexdigest()
MODEL_SIZE = os.path.getsize(MODEL_PATH)

app = FastAPI(title="SignBridge Cloud API")


class Features(BaseModel):
    features: list[float]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/predict")
def predict(f: Features):
    if len(f.features) != model.n_features_in_:
        raise HTTPException(
            status_code=422,
            detail="attendu %d valeurs, recu %d" % (model.n_features_in_, len(f.features)),
        )
    x = np.asarray(f.features, dtype=float).reshape(1, -1)
    p = model.predict_proba(x)[0]
    mass = float(p[mask].sum())
    if mass <= 0.0:
        return {"word": None, "conf": 0.0, "mass": 0.0}
    q = np.where(mask, p, 0.0) / mass
    i = int(q.argmax())
    return {"word": names[i], "conf": float(q[i]), "mass": mass}


@app.get("/modele/latest")
def latest():
    return {
        "version": MODEL_HASH[:12],
        "size": MODEL_SIZE,
        "n_features": int(model.n_features_in_),
        "n_classes": len(names),
        "vocab": API_VOCAB,
    }
