# Contribution — Section 4.2 (Communication, sécurité et robustesse)

*Rédigé par AKLIL Lyna — à intégrer dans la section 4.2 du rapport final.*

---

## 4.2 Sécurité des échanges, infrastructure unifiée et tests de coupure

### Infrastructure reproductible
L'ensemble de l'infrastructure locale (broker Mosquitto sécurisé et API REST FastAPI) est orchestré par un unique fichier `02_Code_Source/docker-compose.yml`. Les secrets (clé d'API dans `02_Code_Source/.env`, mots de passe hachés dans `02_Code_Source/fog/config/passwd`, clés privées TLS `*.key`) sont exclus de Git ; seuls les modèles `.env.example` et `passwd.example` sont versionnés.

### Authentification, ACL et TLS sur Mosquitto
Le broker Eclipse Mosquitto 2.1.4 refuse les connexions anonymes (`allow_anonymous false`) et applique des droits par rôle (moindre privilège) via `acl_file` : `esp32` écrit `edge/#` et lit `bracelet/cmd` ; `vision` écrit `fog/word` et `fog/drift` ; `stt` écrit `fog/text` ; `tts` lit `fog/word` ; `nodered` lit `#` et écrit `bracelet/cmd`. Les 5 tests automatiques (`02_Code_Source/fog/test_securite.py`) réussissent [M] : bon identifiant accepté, mauvais mot de passe refusé, anonyme refusé, publication interdite (`esp32` → `fog/word`) ignorée, abonnement interdit (`vision` → `edge/alert`) sans réception (`03_Simulation/preuves/resultat_test_securite.txt`).

Un écouteur **TLSv1.3** a été ajouté sur le port `8883` avec une autorité de certification locale (`SignBridge-CA`, extensions X.509 v3 `basicConstraints=CA:TRUE` et `keyUsage=keyCertSign,cRLSign`) et un certificat serveur incluant un nom alternatif (`SAN: DNS:localhost, IP:127.0.0.1`). Les 4 tests TLS réussissent [M] (`03_Simulation/preuves/resultat_test_tls.txt`) : connexion acceptée avec `ca.crt` (`TLSv1.3`, `TLS_AES_256_GCM_SHA384`), refusée sans `ca.crt` (code retour 14 et `SSLCertVerificationError` côté Python).

La capture réseau comparative (`03_Simulation/preuves/capture_mqtt_1883_vs_8883.pcap`, résumé dans `capture_reseau_resume.txt`) montre que sur le port `1883`, l'identifiant et le mot de passe (mot de passe factice de démonstration) circulent en clair, alors que sur le port `8883` (TLSv1.3), ni les identifiants, ni le topic, ni le message ne sont lisibles.

### Sécurité et téléchargement du modèle sur l'API REST
L'API FastAPI (`02_Code_Source/cloud/api.py`, `scikit-learn==1.6.1`) expose `GET /health` et `GET /modele/latest` sans authentification, et protège `POST /predict` et `GET /modele/download` (renvoi du modèle avec l'en-tête `X-Model-Version`) par une clé `X-API-Key` comparée en temps constant (`secrets.compare_digest`). Les 7 tests d'authentification réussissent [M] (`03_Simulation/preuves/resultat_test_api_auth.txt`) : HTTP `401` sans clé ou avec une mauvaise clé, HTTP `200` avec la bonne clé (`65` octets pour `/predict`, `15 916 046` octets pour `/modele/download`).

### Robustesse aux coupures (R1 et R2)
- **R1 — Coupure du broker sécurisé (`test_robustesse_r1.py`, 30 s, 1 msg/s, 75 messages)** [M] (`03_Simulation/mesures/r1_resultats.txt`) :
  - **QoS 0** (3 essais de 30 s) : **31 messages perdus sur 75** à chaque essai (29 à 30 pendant la coupure, 1 à 2 hors coupure) ; reconnexion en 0,1 à 1,1 s.
  - **QoS 1** (3 essais de 30 s) : **0 message perdu sur 75** à chaque essai, 0 doublon ; reconnexion en 0,0 à 1,0 s ; délai des messages retenus de 0,7 à 31,0 s.
- **R2 — Coupure de l'API REST (`test_robustesse_r2.py`, 30 s, 1 req/s)** [M] (`03_Simulation/mesures/r2_resultats.txt`) :
  - Arrêt propre (`stop`) : **47,2 s** de coupure vue par le client, reprise `200` en **14,2 s** après la fin du redémarrage (`15,6 s` après son début), 100 % des requêtes réussies avant et après.
  - Arrêt brutal (`kill`) : **43,1 s** de coupure vue par le client, reprise `200` en **12,3 s** après la fin du redémarrage (`13,1 s` après son début), 100 % des requêtes réussies avant et après.
  - Empreinte du modèle (`/modele/latest`) identique avant et après (`1463cd50d134`).

### Limites honnêtes
- L'ESP32 simulé dans Wokwi reste sur le broker public (`broker.hivemq.com:1883`, sans TLS ni authentification), car le simulateur ne peut pas atteindre `localhost`.
- Le certificat TLS est auto-signé (autorité locale `SignBridge-CA`) ; en production, il faudrait un certificat émis par une autorité reconnue.
- L'API utilise une clé partagée unique sur HTTP en réseau local de confiance (sans TLS côté HTTP).
- Le port `1883` demeure actif localement pour les tests comparatifs clair/chiffré.
