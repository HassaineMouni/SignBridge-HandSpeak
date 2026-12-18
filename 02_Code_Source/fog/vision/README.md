# SignBridge – Module Fog : vision (signes → mot → MQTT)

## 1. Rôle

Ce module tourne sur le PC (couche **Fog**). Il lit la webcam, extrait les 21 points de la main avec MediaPipe, reconnaît un signe statique avec un Random Forest, puis publie le mot reconnu sur le broker MQTT. **Seuls le mot et sa confiance quittent le PC : la vidéo reste locale.**

```
webcam → MediaPipe Hands (21 points) → normalisation + 19 caractéristiques (82 valeurs)
       → Random Forest (probabilités renormalisées sur 27 classes) → seuil 0,40
       → stabilité 4 images → MQTT  m2i2a/equipe26/fog/word  (QoS 1)
```

Vocabulaire de la démonstration : 27 classes statiques, les chiffres `0`–`9` et les lettres `b c d f g h i k l p r u v w x y z`. Les mots et les autres lettres du modèle complet (175 classes) sont volontairement ignorés (voir « Limites »).

## 2. Fichiers

| Fichier | Rôle |
|---|---|
| `infer_and_publish.py` | Script principal : webcam ou image, reconnaissance, publication MQTT |
| `inference.py` | Chargement du modèle, normalisation des points, 19 caractéristiques géométriques (même code qu'à l'entraînement, par Boulali) |
| `model_optimise.joblib` | Modèle (dictionnaire `model` + `label_encoder`), à placer dans le même dossier que `inference.py` (voir § 4) |
| `eval_webcam.py` | Évaluation interactive : 10 essais × 6 signes (5, 3, y, l, i, b), écrit `eval_webcam.csv` |
| `mesure_latence.py` | Mesure du temps de bout en bout (MediaPipe, prédiction, publication, accusé du broker), écrit `latence_bout_en_bout.csv` |
| `eval_webcam_campagne_A.csv`, `eval_webcam_campagne_B.csv` | Résultats bruts des deux campagnes (voir § 7) |

## 3. Installation (Windows, testé sous Windows 11)

Prérequis : Python 3.12, une webcam. Le script ouvre la caméra avec `cv2.CAP_DSHOW` (Windows).

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install mediapipe==0.10.21 paho-mqtt==2.2.0 scikit-learn==1.6.1 opencv-python numpy joblib
```

Versions testées : mediapipe 0.10.21, paho-mqtt 2.2.0, scikit-learn 1.6.1. La version de scikit-learn doit rester la même que celle de l'entraînement : un fichier `.joblib` n'est pas garanti d'être lisible avec une autre version. Les versions de numpy et d'opencv-python ne sont pas figées ici ; lancer `pip freeze > requirements.txt` après une installation qui fonctionne.

Le script doit toujours être lancé **depuis le venv activé** (sinon : `ModuleNotFoundError: mediapipe`).

## 4. Récupérer le modèle

- Modèle compressé (15,18 Mo), dans le dépôt : https://github.com/HassaineMouni/SignBridge-HandSpeak/blob/main/02_Code_Source/ia/model_optimise.joblib
- Dossier IA complet : https://github.com/HassaineMouni/SignBridge-HandSpeak/tree/main/02_Code_Source/ia
- Le modèle brut de 760 Mo (trop gros pour GitHub) se régénère avec :
  `jupyter nbconvert --to notebook --execute 02_Code_Source/ia/train_signbridge.ipynb`

Copier `model_optimise.joblib` à côté de `inference.py`. Les mesures du rapport (Jalon 2, section 6.1) ont été faites avec le **modèle brut de 760 Mo** ; la précision du modèle compressé n'a pas été mesurée.

## 5. Utilisation

```powershell
# Webcam + publication MQTT (q pour quitter)
python infer_and_publish.py

# Webcam, sans MQTT : affiche seulement le JSON
python infer_and_publish.py --dry-run

# Une image au lieu de la webcam (pas de miroir)
python infer_and_publish.py --image chemin\vers\image.jpg --dry-run
```

La fenêtre affiche `signe confiance (masse)`, par exemple `c 0.63 (masse 0.17)`. La confiance est **relative** : les probabilités sont renormalisées sur les 27 classes, la masse est la part de probabilité que le modèle donne à ces 27 classes avant renormalisation.

### Paramètres (en tête de `infer_and_publish.py`)

| Paramètre | Valeur | Effet |
|---|---|---|
| `THRESHOLD` | 0,40 | confiance minimale (après renormalisation) pour publier |
| `MIN_MASS` | 0,10 | masse minimale sur les 27 classes ; en dessous, aucun résultat |
| `STABLE_N` | 4 | même résultat sur 4 images de suite avant de publier |
| `COOLDOWN_S` | 2,0 s | délai avant de republier le même signe |
| `FLIP` | `True` | miroir horizontal (webcam uniquement) |
| `ALLOWED` | 27 classes | vocabulaire de la démonstration |
| MediaPipe | détection 0,6 ; suivi 0,5 ; 1 main | |

## 6. Message MQTT

- Broker : `broker.hivemq.com`, port `1883` (broker public, sans authentification)
- Topic : `m2i2a/equipe26/fog/word`, QoS 1, retain désactivé
- Identifiant client : `vision-fog` (un seul script à la fois : deux clients de même identifiant se déconnectent mutuellement)

```json
{"ts": 1796228433090, "word": "b", "conf": 0.82}
```

`ts` est l'heure de publication en millisecondes. Vérifier la réception depuis un autre terminal :

```powershell
mosquitto_sub -h broker.hivemq.com -p 1883 -t "m2i2a/equipe26/#" -F "%I %t %p" -q 1
```

Le broker étant public, n'importe qui peut lire et publier sur ces topics : ne jamais y mettre de données personnelles.

## 7. Évaluation sur webcam (étiquette [M], mesuré)

```powershell
python eval_webcam.py        # demande « Qui signe ? », puis 10 essais par signe
```

Chaque essai : la personne fait le signe demandé et appuie sur ESPACE quand elle le juge correct. Le script enregistre la prédiction (classe la plus probable parmi les 27, **sans seuil**) et la confiance. ESPACE ne valide que si le modèle répond ; un essai sans réponse n'est donc pas compté comme un échec. Le CSV n'a pas d'en-tête (colonnes : signeur, signe demandé, prédiction, confiance) et est complété à chaque lancement.

| | Essais valides | Bien reconnus |
|---|---|---|
| Campagne A (sessions 1 à 3, deux signeurs) | 170 | 161 (94,7 %) |
| Campagne B (sessions 4 à 6, trois autres signeurs) | 180 | 177 (98,3 %) |
| Total | 350 | 338 (96,6 %) |

- Dans `eval_webcam_campagne_A.csv`, les lignes 61 à 70 (session 2, signe 5) sont **invalides** : un autre signe (`b`) avait été exécuté. Elles sont exclues des statistiques, conservées dans le fichier brut.
- Avec le seuil de 0,40, 281 essais sur 350 (80,3 %) produisent un message correct publié ; 97,6 % des messages publiés sont corrects.
- Temps de prédiction (hors MediaPipe) : 68,0 à 95,0 ms selon la session, moyenne sur toutes les images où une main est détectée. Il est affiché à la fin de la session mais **n'est pas enregistré** dans le CSV.
- Machine de mesure : AMD Athlon Silver 3050U, 6 Go de RAM, Windows 11 Home, webcam d'ordinateur portable.

### Temps de bout en bout

```powershell
python mesure_latence.py        # 100 images (python mesure_latence.py 200 pour 200)
```

Le script ignore 30 images d'échauffement, publie sur `m2i2a/equipe26/test/latence` (pas sur `fog/word`) avec l'identifiant `vision-fog-latence`, et écrit `latence_bout_en_bout.csv` (étapes : MediaPipe, prédiction, publication, accusé PUBACK du broker). Le temps de la caméra et les 4 images de stabilité ne sont pas comptés. Débit de bout en bout observé : environ 6 images par seconde sur la machine ci-dessus.

## 8. Limites connues

- **Signes statiques seulement.** Le modèle voit une image à la fois : un mot en mouvement est confondu avec une lettre de forme proche (par exemple « cousin » avec la lettre C). D'où le vocabulaire restreint à 27 classes.
- **Confiance relative** : renormalisée sur 27 classes, elle ne mesure pas la certitude absolue du modèle.
- **Peu de signeurs** (cinq) et un seul fond clair ; pas d'évaluation en lumière faible.
- **Un seul client MQTT** `vision-fog` à la fois ; broker public sans chiffrement ni authentification.
- Aucune main détectée : aucun message n'est publié (vérifié sur 60 s sans main : 0 message).

## 9. Dépannage

| Symptôme | Cause probable |
|---|---|
| `ModuleNotFoundError: mediapipe` | venv non activé |
| Fenêtre noire ou erreur caméra | caméra utilisée par une autre application ; `cv2.CAP_DSHOW` est propre à Windows |
| `MQTT connecté : 0` puis rien | rien à publier : aucun signe stable ou confiance < 0,40 |
| Messages en double ou déconnexions | un autre script utilise le même identifiant client |
| Erreur au chargement de `model_optimise.joblib` | fichier absent du dossier, ou version de scikit-learn différente de 1.6.1 |
