# Broker Mosquitto securise (Jalon 3)

Le broker refuse les connexions anonymes et applique des droits par utilisateur (fichier `config/acl`).
Les mots de passe ne sont jamais dans Git : `config/passwd` et `config/passwords.local.txt` sont ignores.

## Utilisateurs et droits
- esp32 : ecrit `edge/#`, lit `bracelet/cmd`
- vision : ecrit `fog/word` et `fog/drift`
- nodered : lit tout (`#`), ecrit `bracelet/cmd`
- stt : ecrit `fog/text`
- tts : lit `fog/word`

## Creer le fichier des mots de passe (une seule fois, dans le dossier fog)
    docker run --rm -it -v "${PWD}\config:/mosquitto/config" eclipse-mosquitto:2 mosquitto_passwd -c /mosquitto/config/passwd esp32
Puis, SANS `-c`, pour vision, nodered, stt et tts :
    docker run --rm -it -v "${PWD}\config:/mosquitto/config" eclipse-mosquitto:2 mosquitto_passwd /mosquitto/config/passwd vision

## Droits sur les fichiers (obligatoire, sinon le broker s'arrete avec "Unable to open pwfile")
    docker run --rm -v "${PWD}\config:/mosquitto/config" eclipse-mosquitto:2 sh -c "chown mosquitto:mosquitto /mosquitto/config/passwd /mosquitto/config/acl; chmod 0700 /mosquitto/config/passwd /mosquitto/config/acl"

## Lancer et tester
Depuis `02_Code_Source/` (recommande, lance broker et API) :
    Copy-Item .env.example .env   # puis renseigner API_KEY
    docker compose up -d --build

Ou depuis `02_Code_Source/fog/` (broker seul) :
    docker compose up -d
    python test_securite.py
Le test lit `config/passwords.local.txt` (lignes `utilisateur : motdepasse`, fichier local non commite).

## TLS (port 8883)
Les certificats sont dans `config/certs/` (`ca.crt`, `server.crt` avec SAN `DNS:localhost,IP:127.0.0.1`).
Les cles privees (`*.key`), `*.csr` et `*.srl` sont ignorees par Git.
- Test avec `ca.crt` : accepte (TLSv1.3, `TLS_AES_256_GCM_SHA384`).
- Test sans `ca.crt` : refuse (`SSLCertVerificationError` cote Python, code retour 14 avec `mosquitto_pub`).
- Preuves : `03_Simulation/preuves/resultat_test_tls.txt` et `capture_mqtt_1883_vs_8883.pcap`.

## Limites
- Le port 1883 reste ouvert localement pour compatibilite et comparaison clair/chiffre.
- Certificat auto-signe (`SignBridge-CA`) : chaque client Python doit passer `ca_certs="ca.crt"`.
- Une publication interdite est ignoree sans message d'erreur : la preuve est l'absence du message.
- Wokwi reste sur le broker public (decision D5).
