# SignBridge – Équipe HandSpeak (n° 26)

Système intelligent bidirectionnel de traduction de la langue des signes, sur une architecture Edge / Fog / Cloud.
Master 2 I2A, UMBB – Module Systèmes embarqués et IoT (Dr. Djerbi) – 2026-2027.
**État du dépôt : Jalon 3** (remise du 20 décembre 2026).

- **Chaîne A** : signes vers mot (webcam, MediaPipe, Random Forest, publication MQTT sur `fog/word`), avec un détecteur de dérive de la confiance (`fog/drift`).
- **Chaîne B** : voix vers texte (STT Vosk en direct publié sur `fog/text`, affiché sur le tableau de bord Node-RED qui simule l'écran OLED) ; synthèse vocale (TTS) des mots reconnus.
- **Chaîne C** : alerte de parole détectée par l'ESP32 (`edge/alert`), qui déclenche via Node-RED une commande sur `bracelet/cmd` ; un bracelet simulé sous Wokwi (ESP32 avec LED et buzzer) reçoit cette commande et s'active (captures dans `03_Simulation/jalon3_edge_bracelet/`).

L'ESP32 est simulé sous Wokwi ; le script de vision tourne sur un PC avec une vraie webcam. Seuls des coordonnées et des mots circulent sur le réseau, jamais la vidéo.

- Dépôt : https://github.com/HassaineMouni/SignBridge-HandSpeak
- Simulation Wokwi (publique) : https://wokwi.com/projects/481466926377402369
- Lien direct de la simulation Wokwi : https://wokwi.com/projects/481466926377402369
- lien simulation wokwi "bracelet" : https://wokwi.com/projects/483856925881245697

## Ce qui est livré au Jalon 3

| Module | Livrables | Où |
|---|---|---|
| Edge (ESP32) | Firmware FreeRTOS, alerte en QoS 1, champ `ts`, modèle Edge exécuté sur des vecteurs de test rejoués (messages `edge/word`), bracelet simulé (LED et buzzer) | `02_Code_Source/edge/` et `03_Simulation/jalon3_edge_bracelet/` |
| Broker MQTT | Mosquitto sous Docker avec mots de passe et règles d'accès, tests de sécurité, journaux | `02_Code_Source/fog/` (`config/`, `SECURITE_BROKER.md`, `test_securite.py`) et `03_Simulation/preuves/` |
| Vision (Fog) | Script de vision, backends de classification, détecteur de dérive, jeu de test webcam, banc de mesure | `02_Code_Source/fog/vision/` et `04_Donnees/` |
| Parole (Fog) | STT en direct (`stt_live.py`), TTS (`tts_speaker.py`), mesures de délais | `02_Code_Source/fog/stt_tts/` |
| Tableau de bord (Fog) | Node-RED : jauges, graphique d'historique, déduplication par `ts`, texte parlé, alerte de dérive, base SQLite | `02_Code_Source/fog/nodered/` |
| Cloud | API REST FastAPI (`/health`, `/predict`, `/modele/latest`) et Dockerfile | `02_Code_Source/cloud/` |
| IA | Fonction des caractéristiques (`features.py`), jeu de test, modèle compressé, modèle 27 classes, modèle Edge | `02_Code_Source/ia/`, `04_Donnees/`, `02_Code_Source/edge/` |
| Preuves | Journaux et captures du test complet du 20 décembre 2026 | `03_Simulation/` |
| Planification | Gantt (Excel et PDF) | `05_Planification/` |

## Équipe

| Nom | Rôle |
|---|---|
| SEFSAF Samia | Cheffe de projet, pipeline de vision au Fog, détecteur de dérive, banc de mesure |
| BOULALI Djennat | Jeu de données, modèles de reconnaissance (compressé, 27 classes, Edge) |
| LALLAOUI Ouarda | Firmware ESP32 (FreeRTOS, Wokwi), modèle Edge sur l'ESP32 |
| AKLIL Lyna | Broker MQTT sécurisé (Docker, mots de passe, ACL), API REST Cloud, topics et QoS |
| AHMID Rodeyna | Services de parole (STT en direct, TTS), document d'architecture |
| HASSAINE Mouni | Dépôt GitHub, Gantt, tableau de bord Node-RED et base SQLite |

## Organisation du dépôt

| Dossier | Contenu |
|---|---|
| `00_Equipe` | Fiche d'équipe, déclaration d'usage de l'IA |
| `01_Rapport` | Documents d'architecture et rapports des jalons |
| `02_Code_Source/edge` | Firmware ESP32 (`sketch.ino`, `diagram.json`), vecteurs de test (`test_data.h`) |
| `02_Code_Source/fog` | Broker MQTT (`config/`), Node-RED (`nodered/`), vision (`vision/`), STT/TTS (`stt_tts/`) |
| `02_Code_Source/cloud` | API REST FastAPI et Dockerfile |
| `02_Code_Source/ia` | Notebooks, modèles, liste des classes, `features.py` |
| `03_Simulation` | Liens Wokwi, captures, journaux et preuves (`preuves/`) |
| `04_Donnees` | Jeux de données et de test, description des variables |
| `05_Planification` | Gantt (Excel et PDF) |
| `06_Presentation` | Diaporama de soutenance |
| `07_Video` | Vidéo de démonstration (ou lien) |
| `08_Startup` | Non concerné (voie Recherche) |
| `09_Materiel_reel` | Non réalisé (bonus ; simulation uniquement) |

## Contrat MQTT

Broker public pour la simulation : `broker.hivemq.com`, port 1883, sans TLS ni mot de passe (aucune donnée personnelle ; Wokwi ne peut pas joindre un broker local).
Préfixe des topics : `m2i2a/equipe26/`

| Topic | De vers | Exemple de message | QoS |
|---|---|---|---|
| `edge/sensors` | ESP32 vers Node-RED | `{"ts":…,"mic":…,"light":…,"accelX":…,"micNorm":…,"lightNorm":…,"level":…,"speech":…}` | 0 |
| `edge/alert` | ESP32 vers Node-RED | `{"dev":"esp32-box-warda-test","ts":…,"speech":true,"level":0.504}` | 1 |
| `edge/word` | ESP32 (modèle Edge) vers Node-RED | `{"ts":…,"idx":…,"cls":…,"us":…}` | 1 |
| `fog/word` | Script de vision vers Node-RED | `{"ts":…,"word":"b","conf":0.83}` | 1 |
| `fog/text` | STT (Vosk) vers Node-RED | `{"ts":…,"word":"…","final":true}` | 1 |
| `fog/drift` | Script de vision vers Node-RED | `{"ts":…,"state":"drift","conf_moy":…,"baseline":…}` | 1 |
| `bracelet/cmd` | Node-RED vers bracelet | `{"ts":…,"pattern":"short"}` | 1 |

Ce tableau décrit les messages réellement publiés, relevés dans les journaux du test complet du 20 décembre 2026 (`03_Simulation/preuves/`). Le contrat initial prévoyait des valeurs normalisées entre 0 et 1 ; le firmware envoie en plus les mesures brutes (`mic`, `light` entre 0 et 4095, `accelX`).
Les messages portent un champ `ts` (l'ESP32 envoie `millis()`, en millisecondes depuis son démarrage ; les autres modules, l'heure Unix en millisecondes). Node-RED ignore un message de `edge/alert` ou de `fog/word` dont le `ts` a déjà été reçu parmi les 50 derniers (déduplication). Retain désactivé partout.

## Relancer chaque module

Ordre conseillé pour un test complet : broker, Node-RED, ESP32 Wokwi, script de vision, STT, TTS.

### 1. Broker MQTT
Pour la simulation, aucun démarrage : le broker public `broker.hivemq.com:1883` est utilisé.
Un Mosquitto local avec mots de passe et règles d'accès est disponible pour la démonstration de sécurité (Docker nécessaire ; voir `02_Code_Source/fog/SECURITE_BROKER.md`) :

    cd 02_Code_Source/fog
    docker compose up -d

Vérifier les messages : `mosquitto_sub -h broker.hivemq.com -t "m2i2a/equipe26/#" -v`

### 2. Node-RED (tableau de bord, base SQLite, commande du bracelet)
Prérequis : Node.js (version LTS). Détails : `02_Code_Source/fog/nodered/README.md`. En résumé :

    npm install -g --unsafe-perm node-red
    node-red

1. Ouvrir http://localhost:1880, menu Gérer la palette, installer `node-red-dashboard` et `node-red-node-sqlite`.
2. Menu Importer, coller le contenu de `02_Code_Source/fog/nodered/flow.json`, puis Déployer.
3. Adapter le chemin de la base `signbridge.db` dans le nœud de configuration SQLite.
4. Tableau de bord : http://localhost:1880/ui

### 3. ESP32 simulé (Wokwi)
Ouvrir https://wokwi.com/projects/481466926377402369 et cliquer sur Play.
Le code est dans `02_Code_Source/edge/sketch.ino`. Attendre la confirmation de connexion MQTT dans le moniteur série ; pour déclencher une alerte, monter le potentiomètre du micro.

### 4. Script de vision (Chaîne A)
Python 3.12, avec MediaPipe 0.10.21, paho-mqtt 2.2.0 et scikit-learn 1.6.1 (versions utilisées pour les essais ; liste complète dans `requirements.txt`). Détails, paramètres et résultats d'évaluation : `02_Code_Source/fog/vision/README.md`.

    cd 02_Code_Source/fog/vision
    python -m venv venv
    venv\Scripts\activate        # Windows
    pip install -r requirements.txt
    python infer_and_publish.py            # webcam, publie sur fog/word
    python infer_and_publish.py --dry-run  # affiche le JSON sans publier
    python infer_and_publish.py --image chemin/image.png

Le script a besoin du modèle de reconnaissance, placé à côté de `inference.py` (voir la section « Modèle de reconnaissance »).

### 5. Parole : STT en direct et TTS (Chaîne B)
Détails, dépendances et mesures de délais : `02_Code_Source/fog/stt_tts/README.md`.

    cd 02_Code_Source/fog/stt_tts
    pip install -r requirements.txt
    python stt_live.py        # micro, Vosk, publie sur fog/text
    python tts_speaker.py     # s'abonne à fog/word et prononce chaque mot (Windows, SAPI5)

Les scripts se connectent par défaut au broker public ; la variable d'environnement `MQTT_HOST` permet de changer d'adresse.

### 6. API Cloud
    cd 02_Code_Source/cloud
    docker compose up -d

Routes : `/health`, `/predict` (82 caractéristiques en entrée, mot et confiance en sortie), `/modele/latest` (version et taille du modèle). Détails : `02_Code_Source/cloud/README.md`.

## Modèle de reconnaissance

Le modèle compressé (`model_optimise.joblib`, 15,18 Mo) est dans le dépôt : `02_Code_Source/ia/model_optimise.joblib`.
Pour que `infer_and_publish.py` le trouve, le copier dans le dossier du script (`inference.py` le charge depuis son propre dossier) :

    copy 02_Code_Source\ia\model_optimise.joblib 02_Code_Source\fog\vision\      # Windows

Le modèle brut d'origine (environ 760 Mo, trop volumineux pour GitHub) se régénère avec :

    jupyter nbconvert --to notebook --execute 02_Code_Source/ia/train_signbridge.ipynb

Les mesures du rapport du Jalon 2 (section 6.1 : 338 essais sur 350 bien reconnus, 68 à 95 ms par prédiction) ont été faites avec le modèle brut de 760 Mo. Les mesures du modèle compressé, du modèle 27 classes et du modèle Edge sont dans le rapport du Jalon 3. La version de scikit-learn doit rester la même (1.6.1) que celle de l'entraînement.

## Preuves du test complet (20 décembre 2026)

Deux enregistrements indépendants des messages MQTT (`m2i2a/equipe26/#`) sont dans `03_Simulation/` :

| Fichier | Enregistré par | Période | Contenu |
|---|---|---|---|
| `preuves/journal_test_complet_mouni_20dec.txt` | HASSAINE Mouni | 18:36 à 18:41 | 165 messages, six topics |
| `preuves/journal_final_samia_20dec.txt` | SEFSAF Samia | 18:36 à 18:56 | 386 messages, six topics |
| `capture_test_complet_20dec.png` | HASSAINE Mouni | 18:13 | Tableau de bord : capteurs, alerte, mot reconnu, texte parlé, dérive |
| `jalon3_edge_bracelet/` | LALLAOUI Ouarda | – | Captures : circuit Edge, inférence Edge, bracelet simulé et réception de `bracelet/cmd`, messages sur le broker, utilisation Flash et RAM |

On y voit l'alerte de l'ESP32 suivie, environ 150 ms plus tard, de la commande `bracelet/cmd` publiée par Node-RED. Les modules n'ont pas tous publié pendant toute la durée de chaque enregistrement.

## Limites connues

- La déduplication de Node-RED ne fonctionne que si l'émetteur envoie un champ `ts`.
- Pour la simulation, les modules utilisent le broker public sans chiffrement ; la sécurité (mots de passe, règles d'accès) est démontrée sur un Mosquitto local avec des clients Python (`02_Code_Source/fog/test_securite.py`).
- Les champs lus sur `edge/sensors` (`mic`, `light`, `accelX`) diffèrent du contrat initial du rapport du Jalon 2.
- Le tableau de bord n'a pas de test automatisé : la recette se fait avec des blocs de test (voir `02_Code_Source/fog/nodered/README.md`).

## Règles de l'équipe

- Commits petits et fréquents, avec un message clair.
- Aucun mot de passe ni clé dans le dépôt ou dans un projet Wokwi public (seuls des fichiers d'exemple, comme `passwd.example`).
- Usage de l'IA générative déclaré dans le rapport (annexe C) et dans `00_Equipe`.
