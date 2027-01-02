# Mise à jour du modèle à distance (tâche 2) : démonstration à filmer

## Préparation (une fois)
1. Copier `update_model.py` et `infer_and_publish.py` dans `fog\vision\`.
2. Ajouter dans `cloud\api.py` le contenu de `route_download_api.py`, puis, dans `cloud\` : `docker compose up -d --build`.
3. Dans `fog\vision\` (PowerShell) :

       Copy-Item model_compresse.joblib sauvegarde_model_compresse.joblib
       Copy-Item model_compresse.joblib modele_fog.joblib
       python -c "import joblib; b=joblib.load('model_compresse.joblib'); b['version']='v2'; joblib.dump(b,'model_v2.joblib',compress=3)"

`modele_fog.joblib` est la copie de la vision ; `model_compresse.joblib` est le fichier servi par l'API
(volume de `docker-compose.yml`). `model_v2.joblib` contient la même forêt, dans un fichier différent :
on démontre la livraison, pas une amélioration du modèle. Le dire à l'oral et dans le rapport.

## Démonstration
1. Terminal 2 : `mosquitto_sub -h broker.hivemq.com -t "m2i2a/equipe26/#" -v`
2. Terminal 3 :

       python infer_and_publish.py --backend cloud --url http://127.0.0.1:8000 --model modele_fog.joblib --update-url http://127.0.0.1:8000

3. Signer 10 s. Aucune ligne `[MAJ]` ne doit apparaître (même empreinte).
4. Publier la nouvelle version : dans `fog\vision\` (terminal 4), `Copy-Item model_v2.joblib model_compresse.joblib`,
   puis dans `cloud\` : `docker compose restart api`.
5. Garder la main visible. Attendu : repli local pendant le redémarrage, `[MAJ] nouvelle version ...`,
   message `fog/status` `modele_mis_a_jour`, puis retour à `cloud`. L'ordre peut varier.
6. Ouvrir http://127.0.0.1:8000/modele/latest : la version doit être celle affichée par la vision.

## Remise en état
    Copy-Item sauvegarde_model_compresse.joblib model_compresse.joblib
puis `docker compose restart api`.

## Limites
- L'empreinte détecte un fichier abîmé ; elle ne prouve pas l'origine du fichier (HTTP sans TLS ni clé).
- Charger un fichier joblib exécute du code : n'utiliser que l'API de l'équipe.
- Quand l'API aura une clé (`X-API-Key`), `update_model.py` et `backends.py` devront l'envoyer.
- La référence de dérive doit être remesurée après un vrai changement de modèle.
