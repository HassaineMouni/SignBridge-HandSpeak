# Cloud : API REST (FastAPI)

Sert le modele de reconnaissance de signes (`02_Code_Source/ia/model_optimise.joblib`).

## Lancer
    cd 02_Code_Source/cloud
    Copy-Item .env.example .env
Ouvrir `.env` et remplacer la valeur par la cle d'API donnee en message prive (jamais dans Git : `.env` est ignore). Puis :

    docker compose up -d --build

Necessite Docker Desktop. Le modele est lu en lecture seule depuis `../ia/`. L'API met quelques secondes a demarrer : attendre que `/health` reponde avant de tester.
scikit-learn est fixe a la version 1.6.1 (version d'enregistrement du modele).

## Authentification
Les routes `/predict` et `/modele/download` exigent l'en-tete `X-API-Key: <cle>`. Sans cle ou avec une mauvaise cle : reponse 401. `/health` et `/modele/latest` restent ouvertes.

## Routes
- `GET /health` : `{"status":"ok"}`
- `GET /modele/latest` : version (hash du fichier), taille, nombre de caracteristiques et de classes, vocabulaire servi
- `POST /predict` : corps `{"features":[...82 valeurs...]}`, reponse `{"word":..., "conf":..., "mass":...}`
- `GET /modele/download` : telecharge le fichier du modele (en-tete `X-Model-Version`)

## Vocabulaire
Par defaut l'API sert 24 classes (`API_VOCAB=24`, sans z, 2 et 6, a garder identique a `ALLOWED` du script de vision) et renormalise les probabilites. `API_VOCAB=27` sert les 27 classes du Jalon 2, `API_VOCAB=all` les 175 classes. Les seuils de decision restent dans le script de vision.

## Tester
    curl.exe http://localhost:8000/health
    curl.exe -X POST -H "X-API-Key: <cle>" -H "Content-Type: application/json" -d "@vecteur.json" http://localhost:8000/predict

## Limites
Une seule cle partagee, sans TLS : usage de test dans un reseau de confiance, a ne pas exposer sur Internet.

## Cle d'API (obligatoire)
Creer un fichier `.env` a partir de l'exemple, avec une cle de votre choix (`.env` est ignore par Git) :

    cd 02_Code_Source/cloud
    Copy-Item .env.example .env
    # puis modifier .env : API_KEY=votre-cle

Les scripts clients lisent la meme cle dans la variable d'environnement `API_KEY` :

    $env:API_KEY = "votre-cle"

- `/health` et `/modele/latest` : sans cle.
- `/predict` et `/modele/download` : en-tete `X-API-Key`, sinon reponse 401.
- Sans fichier `.env` (ou sans API_KEY), l'API refuse de demarrer.
- Pour publier une nouvelle version du modele : remplacer le fichier, puis `docker compose up -d --force-recreate api`.
