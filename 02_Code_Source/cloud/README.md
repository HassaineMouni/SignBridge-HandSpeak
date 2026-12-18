# Cloud : API REST (FastAPI)

Sert le modele de reconnaissance de signes (`02_Code_Source/ia/model_optimise.joblib`).

## Lancer
    cd 02_Code_Source/cloud
    docker compose up -d --build

Necessite Docker Desktop. Le modele est lu en lecture seule depuis `../ia/`.
scikit-learn est fixe a la version 1.6.1 (version d'enregistrement du modele).

## Tester
    curl.exe http://localhost:8000/health
    curl.exe http://localhost:8000/modele/latest

## Routes
- `GET /health` : `{"status":"ok"}`
- `GET /modele/latest` : version (hash du fichier), taille, nombre de caracteristiques et de classes, vocabulaire servi
- `POST /predict` : corps `{"features":[...82 valeurs...]}`, reponse `{"word":..., "conf":..., "mass":...}`

Par defaut l'API sert les 27 classes du script de vision (`API_VOCAB=27`) et renormalise les probabilites ; `API_VOCAB=all` sert les 175 classes. Les seuils de decision (0,40 et 0,10) restent dans le script de vision.

Aucune authentification : usage de test, a ne pas exposer sur Internet.
