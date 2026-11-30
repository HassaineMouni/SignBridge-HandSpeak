# Node-RED (Fog)

Tableau de bord, base de données SQLite et commande du bracelet.

## Lancer
    npm install -g --unsafe-perm node-red
    node-red
Éditeur : http://localhost:1880 — Tableau de bord : http://localhost:1880/ui

## Modules à installer (Menu, Gérer la palette)
- node-red-dashboard
- node-red-node-sqlite

## Utiliser le flux
Menu, Importer, puis coller le contenu de flow.json.
Adapter le chemin de la base SQLite dans le nœud de configuration « sqlite » (fichier signbridge.db).

## Broker et topics
Broker : broker.hivemq.com (port 1883). Préfixe : m2i2a/equipe26/
- edge/sensors (ESP32, QoS 0), edge/alert (ESP32, QoS 1)
- fog/word (script de vision, QoS 1)
- bracelet/cmd (Node-RED vers bracelet, QoS 1)

## Contenu
- Jauges micro, lumière, accélération, alerte et dernier mot reconnu
- Table SQLite `messages` (ts, topic, payload) : chaque message reçu est enregistré
- Alerte avec parole : commande {"pattern":"short"} publiée sur bracelet/cmd
- Blocs jaunes « Faux ... » et « Test ... » : messages de test sans ESP32

## Limites connues
- L'ESP32 publie `mic` et `light` en valeurs brutes (0 à 4095), alors que le contrat prévoit 0 à 1 :
  les jauges du tableau de bord sont réglées sur un maximum de 4095 en attendant la normalisation.
- Le dernier mot reconnu dépend du script de vision (fog/word), pas encore branché.
