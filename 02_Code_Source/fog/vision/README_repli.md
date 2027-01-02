# Repli automatique Cloud (S1) vers local (S2) : protocole de démonstration (scénario R2)

## Préparation
1. Copier `backends.py`, `infer_and_publish.py` et `test_repli.py` dans `fog/vision/` (garder une copie des anciens).
2. `python test_repli.py` : 5 tests, résultat attendu `OK` (ni modèle, ni API, ni réseau).
3. Vérifier que l'API et la vision utilisent le même modèle (les deux empreintes doivent être égales) :
       certutil -hashfile model_optimise.joblib SHA256
       certutil -hashfile model_compresse.joblib SHA256

## Lancement (trois terminaux)
1. Dossier `cloud/` : `docker compose up -d --build`, puis attendre que http://127.0.0.1:8000/health réponde.
2. `mosquitto_sub -h broker.hivemq.com -t "m2i2a/equipe26/#" -v`
3. Dossier `fog/vision/` : `python infer_and_publish.py --backend cloud --url http://127.0.0.1:8000`

Garder une main visible pendant toute la démonstration : sans main, aucune requête ni aucun essai ne part.

## Scénario A : API arrêtée (connexion refusée)
1. Signer 10 s : la fenêtre affiche `cloud: ...`.
2. Terminal 1 : `docker compose stop api`. Attendu : `repli local: ...`, message `fog/status` `repli_local`, les mots continuent.
3. Attendre 20 s, puis `docker compose start api`.
4. Attendu, après le rechargement du modèle et l'essai suivant (toutes les 10 s) : message `fog/status` `cloud`.

## Scénario B : API bloquée (aucune réponse)
1. `docker compose pause api`. Attendu : l'image se fige à trois reprises (délai de 3 s chacune), puis `repli local`.
2. Ensuite, l'image ne doit plus se figer, même pendant les essais de reprise.
3. `docker compose unpause api` : retour à `cloud` en 10 s environ au plus.

## Relevé [M] (3 essais par scénario, sur le PC de démonstration)
| Scénario | Essai | delai_bascule_s | duree_repli_s | Coupure voulue (s) | Mots publiés pendant le repli |
|---|---|---|---|---|---|
| A | 1 | | | | |
| A | 2 | | | | |
| A | 3 | | | | |
| B | 1 | | | | |
| B | 2 | | | | |
| B | 3 | | | | |

`delai_bascule_s` est compté du début du premier appel en échec à la bascule, pas depuis la commande docker.
`duree_repli_s` est la durée entre la bascule et le retour au Cloud.

## Limites
- Pendant le repli, les essais ne partent que si une main est visible.
- Un échec isolé est compensé par le modèle local sans message de statut.
- Broker sécurisé : ajouter à l'ACL de `vision` le droit d'écriture sur `m2i2a/equipe26/fog/status`,
  sinon le message est ignoré sans erreur.
