# Node-RED (Fog)

Tableau de bord, base SQLite et commande du bracelet (Jalon 3).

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
| fog/text | texte parlé (simulation de l'OLED) : mot en grand, liste des derniers mots, effacée après 10 s | 1 |
| fog/drift | alerte de dérive, éteinte après 30 s sans message, enregistrée dans SQLite | 1 |
| bracelet/cmd | publié par Node-RED : {"ts":…,"pattern":"short"} | 1 |

## Formats attendus
- fog/text : {"ts":…,"word":"…","final":true|false} (la liste ne se remplit que si final est vrai)
- fog/drift : {"ts":…,"conf_moy":…}
- edge/sensors : champs lus mic, light (valeurs brutes 0 à 4095) et accelX (m/s²)

## Contenu (Jalon 3)
- Table SQLite `messages` (id, ts, topic, payload), limitée aux messages de m2i2a/equipe26/
- Déduplication par ts sur edge/alert et fog/word : un message est ignoré si le même ts a déjà été reçu parmi les 50 derniers. Tant que l'ESP32 n'envoie pas de champ ts, il n'y a pas de déduplication.
- Blocs de test : « Faux capteurs », « Fausse alerte », « Faux mot reconnu », « Faux texte », « Fausse dérive », « Test doublon », « Compter les messages par topic » et « Nettoyer : garder seulement equipe26 ».

## Limites connues
- La déduplication dépend du champ ts de l'émetteur.
- Les noms de champs lus (mic, light, accelX) diffèrent du contrat initial du rapport du Jalon 2.
- Le tableau de bord n'a pas de test automatisé : la recette se fait avec les blocs de test.
