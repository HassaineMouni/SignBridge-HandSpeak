# Topics MQTT, niveaux de QoS et droits ACL — SignBridge (Équipe 26)

Ce document récapitule le contrat MQTT final de l'équipe **HandSpeak (n° 26)** : topics, éditeurs/abonnés, niveaux de QoS et droits par utilisateur sur le broker Mosquitto sécurisé.

---

## 1. Brokers utilisés

| Broker | Rôle | Port | Chiffrement | Authentification |
|---|---|---|---|---|
| **Broker sécurisé local** (`signbridge-mosquitto`, Docker) | Tests de sécurité, ACL, TLS, robustesse R1, couche Fog locale | `8883` (TLSv1.3) / `1883` (clair, tests comparatifs uniquement) | TLSv1.3 (`certs/ca.crt`, SAN `DNS:localhost,IP:127.0.0.1`) | Utilisateur + mot de passe + ACL (`allow_anonymous false`) |
| **Broker public** (`broker.hivemq.com`, secours `broker.emqx.io`) | Simulation ESP32 sur Wokwi (ne peut pas atteindre `localhost`) | `1883` | Aucun | Aucune (aucune donnée personnelle ni mot de passe) |

> **Préfixe commun** : `m2i2a/equipe26/`  
> **Lancement unifié** : depuis `02_Code_Source/`, copier `.env.example` vers `.env`, renseigner `API_KEY`, puis exécuter `docker compose up -d --build` (démarre `mosquitto` sur `1883`/`8883` et `api` sur `8000`).

---

## 2. Table des topics, QoS et justifications

| Topic | Publié par (utilisateur) | Lu par (utilisateurs) | QoS | Retain | Justification du QoS |
|---|---|---|---|---|---|
| `m2i2a/equipe26/edge/sensors` | `esp32` | `nodered` | **0** | Non | Mesures périodiques (~1/s) : la perte d'un paquet est sans conséquence car la mesure suivante arrive aussitôt. |
| `m2i2a/equipe26/edge/alert` | `esp32` | `nodered` | **1** (cible) / **0** (Jalon 2 initial) | Non | Événement critique (détection de parole) déclenchant la vibration ; ne doit pas être perdu. |
| `m2i2a/equipe26/edge/word` | `esp32` | `nodered` | **1** | Non | Mot classifié localement (scénario S3) ; événement discret qui ne doit pas être perdu. |
| `m2i2a/equipe26/fog/word` | `vision` | `nodered`, `tts` | **1** | Non | Signe reconnu et stabilisé ; l'utilisateur attend l'affichage/la synthèse vocale. |
| `m2i2a/equipe26/fog/text` | `stt` | `nodered` | **1** | Non | Phrase transcrite (STT) ; événement discret à livrer au moins une fois. |
| `m2i2a/equipe26/fog/drift` | `vision` | `nodered` | **1** | Non | Alerte/retour de dérive du modèle ; signal de supervision important. |
| `m2i2a/equipe26/bracelet/cmd` | `nodered` | `esp32` | **1** | Non | Commande finale de vibration destinée à l'utilisateur ; doit arriver au moins une fois. |

### Pourquoi pas de QoS 2 ?
Le QoS 2 garantit « exactement une fois », mais impose une poignée de main en 4 messages (latence et trafic supplémentaires). Dans SignBridge, un doublon occasionnel est géré par déduplication (par `ts` ou fenêtre de 2 s dans Node-RED) et reste sans gravité : le QoS 1 est donc suffisant.

### Pourquoi `retain` à Non ?
Activer `retain` rejouerait la dernière alerte ou le dernier mot à chaque redémarrage de Node-RED ou du TTS, affichant un événement obsolète comme s'il était neuf.

---

## 3. Droits ACL par utilisateur (`02_Code_Source/fog/config/acl`)

Le principe du **moindre privilège** est appliqué sur le broker sécurisé :

| Utilisateur | Droits en écriture (`write`) | Droits en lecture (`read`) |
|---|---|---|
| `esp32` | `m2i2a/equipe26/edge/#` | `m2i2a/equipe26/bracelet/cmd` |
| `vision` | `m2i2a/equipe26/fog/word`, `m2i2a/equipe26/fog/drift` | *(aucun)* |
| `nodered` | `m2i2a/equipe26/bracelet/cmd` | `m2i2a/equipe26/#` |
| `stt` | `m2i2a/equipe26/fog/text` | *(aucun)* |
| `tts` | *(aucun)* | `m2i2a/equipe26/fog/word` |

- Les mots de passe sont stockés uniquement dans `02_Code_Source/fog/config/passwd` (hachés par `mosquitto_passwd`) et **ignorés par Git**.
- Les clés privées TLS (`*.key`), requêtes (`*.csr`) et fichiers de série (`*.srl`) sont également **ignorés par Git**.

---

## 4. Limites connues
- L'ESP32 simulé dans Wokwi et le flux de démonstration public continuent d'utiliser `broker.hivemq.com:1883` (sans TLS ni authentification), car Wokwi s'exécute côté cloud et ne peut pas atteindre `localhost`.
- Le port `1883` reste ouvert localement sur le conteneur `signbridge-mosquitto` pour la compatibilité et la comparaison clair/chiffré de la capture réseau.
- Le certificat serveur TLS est auto-signé (autorité locale `SignBridge-CA`) : chaque client Python doit fournir `ca.crt`.
