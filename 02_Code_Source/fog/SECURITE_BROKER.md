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
    docker compose up -d
    python test_securite.py
Le test lit `config/passwords.local.txt` (lignes `utilisateur : motdepasse`, fichier local non commite).

## Limites
- Port 1883 sans TLS : les mots de passe circulent en clair sur le reseau.
- Une publication interdite est ignoree sans message d'erreur : la preuve est l'absence du message.
- Wokwi reste sur le broker public (decision D5).
