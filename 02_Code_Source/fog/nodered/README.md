# Node-RED (Fog)

Tableau de bord, base SQLite et commande du bracelet (Jalon 3), panneau « état des couches » (remise finale).

## Lancer
    npm install -g --unsafe-perm node-red
    node-red
Éditeur : http://localhost:1880 — Tableau de bord : http://localhost:1880/ui

## Modules à installer (Menu, Gérer la palette)
- node-red-dashboard
- node-red-node-sqlite

## Utiliser le flux
Menu, Importer, puis coller le contenu de flow.json, et déployer.
Adapter le chemin de la base `signbridge.db` dans le nœud de configuration SQLite.

## Broker et topics
Broker public provisoire : broker.hivemq.com:1883. Préfixe : m2i2a/equipe26/
| Topic | Rôle dans Node-RED | QoS |
|---|---|---|
| edge/sensors | jauges micro, lumière, accélération, graphique d'historique | 0 |
| edge/alert | texte d'alerte et commande du bracelet | 1 |
| fog/word | dernier mot reconnu | 1 |
| fog/text | texte parlé (simulation de l'OLED), effacé après 10 s | 1 |
| fog/drift | « DÉRIVE DÉTECTÉE » si state = drift, « Modèle stable » si state = ok ; retour à « Aucune dérive détectée » après 30 s ; enregistrée dans SQLite | 1 |
| bracelet/cmd | publié par Node-RED : {"ts":…,"pattern":"short"} | 1 |

## Formats attendus
- fog/text : {"ts":…,"word":"…","final":true|false}
- fog/drift : {"ts":…,"state":"drift"|"ok","conf_moy":…} (l'alerte n'est affichée que pour `drift`)
- edge/sensors : champs lus mic, light (0 à 4095) et accelX (m/s²)

## Contenu (Jalon 3)
- Table SQLite `messages` (id, ts, topic, payload), limitée à m2i2a/equipe26/
- Déduplication sur edge/alert et fog/word : message avec `ts` ignoré si ce `ts` a déjà été vu (50 derniers) ; message sans `ts` ignoré s'il est identique au précédent reçu moins de 2 s plus tôt
- Blocs de test : « Faux capteurs », « Fausse alerte », « Faux mot reconnu », « Faux texte », « Fausse dérive », « Test doublon »

## Panneau « État des couches » (remise finale)
Colonne du tableau de bord alimentée par une écoute de `m2i2a/equipe26/#` : Node-RED retient l'heure du dernier message de chaque couche et affiche, toutes les 5 s, un voyant :
| Couche | Topics comptés | Vert jusqu'à | Orange jusqu'à |
|---|---|---|---|
| ESP32 | edge/sensors, edge/alert, edge/word | 15 s | 60 s |
| Vision | fog/word, fog/drift | 30 s | 120 s |
| STT | fog/text | 60 s | 300 s |
| Bracelet | bracelet/cmd | 120 s | 600 s |
| Broker | tout message | 30 s | 120 s |
| API | réponse à `GET http://localhost:8000/health` (toutes les 10 s) | 25 s | 60 s |
Au-delà de l'orange, le voyant est rouge ; gris tant qu'aucun message n'est arrivé. Les seuils des couches pilotées par des événements (parole, alerte) sont plus larges que ceux d'un capteur continu. Une ligne « Dérive » reprend le dernier état de fog/drift, et une courbe montre la confiance (`conf`) des mots reconnus sur 5 minutes.

Pour que le voyant API soit vert, lancer l'API sans Docker, depuis la racine du dépôt :
    python3 -m venv ~/venv_api && ~/venv_api/bin/pip install -r 02_Code_Source/cloud/requirements.txt
    cd 02_Code_Source/cloud && MODEL_PATH=../ia/model_optimise.joblib ~/venv_api/bin/uvicorn api:app --port 8000
Si l'API est éteinte, le voyant API reste rouge (« injoignable ») ; le reste du tableau de bord n'est pas affecté.

## Limites connues
- La déduplication d'un message sans `ts` repose sur un contenu identique dans les 2 s : deux vraies émissions identiques rapprochées sont comptées une seule fois.
- Le voyant API suppose que l'API tourne sur la même machine que Node-RED (localhost:8000).
- Les champs lus (mic, light, accelX) diffèrent du contrat initial du rapport du Jalon 2.
