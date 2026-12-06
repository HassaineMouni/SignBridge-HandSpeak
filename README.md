# SignBridge – Équipe HandSpeak (n° 26)

Système intelligent bidirectionnel de traduction de la langue des signes, sur une architecture Edge / Fog / Cloud.
Master 2 I2A, UMBB – Module Systèmes embarqués et IoT (Dr. Djerbi) – 2026-2027.

- **Chaîne A** : signes vers mot (webcam, MediaPipe, Random Forest, publication MQTT).
- **Chaîne B** : voix vers texte (essais STT/TTS sur PC ; OLED après le Jalon 2).
- **Chaîne C** : alerte par vibration (commande publiée par Node-RED ; bracelet non réalisé).

L'ESP32 est simulé sous Wokwi ; le script de vision tourne sur un PC avec une vraie webcam. Seuls des coordonnées et des mots circulent sur le réseau, jamais la vidéo.

- Dépôt : https://github.com/HassaineMouni/SignBridge-HandSpeak
- Simulation Wokwi (publique) : https://wokwi.com/projects/481466926377402369

## Équipe

| Nom | Rôle |
|---|---|
| SEFSAF Samia | Cheffe de projet, pipeline de vision au Fog |
| BOULALI Djennat | Jeu de données, modèle de reconnaissance de signes |
| LALLAOUI Ouarda | Firmware ESP32 (FreeRTOS, Wokwi) |
| AKLIL Lyna | Broker MQTT, topics et QoS |
| AHMID Rodeyna | Document d'architecture, essais STT / TTS |
| HASSAINE Mouni | Dépôt GitHub, Gantt, tableau de bord Node-RED et base SQLite |

## Organisation du dépôt

| Dossier | Contenu |
|---|---|
| `00_Equipe` | Fiche d'équipe, déclaration d'usage de l'IA |
| `01_Rapport` | Document d'architecture et rapport du Jalon 2 |
| `02_Code_Source/edge` | Firmware ESP32 (`sketch.ino`, `diagram.json`) |
| `02_Code_Source/fog` | Broker MQTT, Node-RED (`nodered/`), vision (`vision/`), STT/TTS (`stt_tts/`) |
| `02_Code_Source/cloud` | API et stockage (après le Jalon 2) |
| `02_Code_Source/ia` | Notebooks, modèles, liste des classes |
| `03_Simulation` | Liens Wokwi, captures, journaux du broker |
| `04_Donnees` | Jeu de données ou script, description des variables |
| `05_Planification` | Gantt (Excel et PDF) |

Les dossiers `06_` à `09_Materiel_reel` de l'arborescence imposée par le cahier des charges ne sont pas encore créés (Jalon 2 : simulation uniquement, pas de matériel réel).

## Contrat MQTT

Broker public provisoire : `broker.hivemq.com`, port 1883, sans TLS ni mot de passe (aucune donnée personnelle).
Préfixe des topics : `m2i2a/equipe26/`

| Topic | De vers | Exemple de message | QoS |
|---|---|---|---|
| `edge/sensors` | ESP32 vers Node-RED | `{"dev":"esp32-box-warda-test","mic":…,"light":…,"accelX":…,"micNorm":…,"lightNorm":…,"level":…,"speech":…}` | 0 |
| `edge/alert` | ESP32 vers Node-RED | `{"dev":"esp32-box-warda-test","speech":true,"level":0.531}` | 0 (1 recommandé) |
| `fog/word` | Script de vision vers Node-RED | `{"ts":…,"word":"b","conf":0.82}` | 1 |
| `bracelet/cmd` | Node-RED vers bracelet | `{"ts":…,"pattern":"short"}` | 1 |

Ce tableau décrit les messages réellement publiés (relevés dans le journal du broker). Le contrat initial prévoyait des valeurs normalisées entre 0 et 1 et l'identifiant `esp32-box` ; le firmware envoie en plus les mesures brutes (`mic`, `light` entre 0 et 4095, `accelX`) et son identifiant est `esp32-box-warda-test`.
L'ESP32 n'envoie pas d'horodatage `ts` : Node-RED ajoute l'heure de réception. `fog/word` et `bracelet/cmd` portent un `ts`.
Le firmware publie `edge/alert` en QoS 0 : le QoS 1 est recommandé (une alerte perdue ne serait pas rejouée) mais n'est pas encore appliqué. Retain désactivé partout.

## Relancer chaque module

Ordre conseillé pour un test complet : broker, Node-RED, ESP32 Wokwi, script de vision.

### 1. Broker MQTT
Au Jalon 2, aucun démarrage : le broker public `broker.hivemq.com:1883` est utilisé (Wokwi ne voit pas un Docker local).
Un Mosquitto local est disponible pour les tests (Docker nécessaire) :

    cd 02_Code_Source/fog
    docker compose up -d

Vérifier les messages : `mosquitto_sub -h broker.hivemq.com -t "m2i2a/equipe26/#" -v`

### 2. Node-RED (tableau de bord, base SQLite, commande du bracelet)
Prérequis : Node.js (version LTS). Voir `02_Code_Source/fog/nodered/README.md`. En résumé :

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

Le script a besoin du modèle de reconnaissance, placé à côté de `inference.py` (voir la section suivante).

### 5. Essais STT et TTS
Voir `02_Code_Source/fog/stt_tts/README.md` (script `test_stt_tts.py`, TTS Windows SAPI5, STT Vosk).

## Modèle de reconnaissance

Le modèle compressé (`model_optimise.joblib`, environ 25 Mo) est dans le dépôt : `02_Code_Source/ia/model_optimise.joblib`.
Pour que `infer_and_publish.py` le trouve, le copier dans le dossier du script (`inference.py` le charge depuis son propre dossier) :

    copy 02_Code_Source\ia\model_optimise.joblib 02_Code_Source\fog\vision\      # Windows

Le modèle brut d'origine (environ 760 Mo, trop volumineux pour GitHub) se régénère avec :

    jupyter nbconvert --to notebook --execute 02_Code_Source/ia/train_signbridge.ipynb

Les mesures du rapport du Jalon 2 (section 6.1 : 338 essais sur 350 bien reconnus, 68 à 95 ms par prédiction) ont été faites avec le modèle brut de 760 Mo. La précision du modèle compressé n'est pas mesurée dans ce rapport. La version de scikit-learn doit rester la même (1.6.1) que celle de l'entraînement.

## Règles de l'équipe

- Commits petits et fréquents, avec un message clair.
- Aucun mot de passe ni clé dans le dépôt ou dans un projet Wokwi public.
- Usage de l'IA générative déclaré dans le rapport (annexe C) et dans `00_Equipe`.
