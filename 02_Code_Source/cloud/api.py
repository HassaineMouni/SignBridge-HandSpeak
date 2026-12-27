import hashlib
import os
import secrets

import joblib
import numpy as np
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

MODEL_PATH = os.environ.get("MODEL_PATH", "model_optimise.joblib")
# Vocabulaire servi : "24" (defaut, Jalon 3 : sans z, 2 et 6), "27" (Jalon 2) ou "all" (175 classes)
API_VOCAB = os.environ.get("API_VOCAB", "24")
VOCAB27 = set(list("0123456789") + list("bcdfghiklpruvwxyz"))
VOCAB24 = set(list("013457" + "89") + list("bcdfghiklpruvwxy"))  # a garder identique a ALLOWED (vision)

API_KEY = os.environ.get("API_KEY", "")
if not API_KEY:
    raise RuntimeError("API_KEY manquante : la definir dans le fichier .env (voir .env.example)")

bundle = joblib.load(MODEL_PATH)
model = bundle["model"]
encoder = bundle["label_encoder"]
names = [str(n) for n in encoder.inverse_transform(model.classes_)]
if API_VOCAB == "all":
    mask = np.ones(len(names), dtype=bool)
elif API_VOCAB in ("24", "27"):
    vocab = VOCAB24 if API_VOCAB == "24" else VOCAB27
    mask = np.array([n in vocab for n in names])
else:
    raise ValueError("API_VOCAB doit valoir 24, 27 ou all (recu : %r)" % API_VOCAB)

with open(MODEL_PATH, "rb") as f:
    MODEL_HASH = hashlib.sha256(f.read()).hexdigest()
MODEL_SIZE = os.path.getsize(MODEL_PATH)

app = FastAPI(title="SignBridge Cloud API")


def check_key(x_api_key: str = Header(default="")):
    if not secrets.compare_digest(x_api_key.encode("utf-8"), API_KEY.encode("utf-8")):
        raise HTTPException(status_code=401, detail="cle d'API absente ou invalide")


class Features(BaseModel):
    features: list[float]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/predict", dependencies=[Depends(check_key)])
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


@app.get("/modele/download", dependencies=[Depends(check_key)])
def download():
    return FileResponse(
        MODEL_PATH,
        media_type="application/octet-stream",
        filename="model_optimise.joblib",
        headers={"X-Model-Version": MODEL_HASH[:12]},
    )
