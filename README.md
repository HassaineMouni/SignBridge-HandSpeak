# SignBridge – Équipe HandSpeak

Système intelligent bidirectionnel de traduction de la langue des signes.
Master 2 I2A, UMBB – Module Systèmes embarqués et IoT (Dr. Djerbi) – 2026-2027.

## Idée du projet
- **Chaîne A** : signes → voix (caméra, points clés MediaPipe, modèle de reconnaissance, synthèse vocale).
- **Chaîne B** : voix → texte affiché sur un écran OLED.
- **Chaîne C** : alerte par vibration (bracelet) quand quelqu'un parle.

Architecture Edge (ESP32) / Fog (PC) / Cloud, communication par MQTT. Simulation uniquement (Wokwi).

## Équipe
| Nom | Rôle |
|---|---|
| SEFSAF Samia | Cheffe de projet, pipeline de vision |
| BOULALI Djennat | Jeu de données et modèle de reconnaissance de signes |
| LALLAOUI Ouarda | Firmware ESP32 (Wokwi) |
| AKLIL Lyna | Broker MQTT et communication |
| AHMID Rodeyna | Document d'architecture, essais STT / TTS |
| HASSAINE Mouni | Dépôt GitHub, Gantt, tableau de bord Node-RED |

## Organisation du dépôt
| Dossier | Contenu |
|---|---|
| `00_Equipe` | Fiche d'équipe, déclaration d'usage de l'IA |
| `01_Rapport` | Document d'architecture (Jalon 2), puis rapport final |
| `02_Code_Source` | `edge/` (ESP32), `fog/` (broker, Node-RED, vision, STT/TTS), `cloud/`, `ia/` (notebooks, modèles) |
| `03_Simulation` | Liens Wokwi, captures, journaux du broker, vidéo |
| `04_Donnees` | Jeu de données ou script, description des variables |
| `05_Planification` | Gantt (fichier Excel et PDF) |

## Comment travailler (5 commandes)
```bash
git clone LIEN_DU_DEPOT      # une seule fois
git pull                     # avant de commencer à travailler
git add .
git commit -m "edge: ajout du capteur de lumière"   # message clair
git push
```

## Règles
- Des commits **petits et fréquents**, avec un message clair : ils comptent dans la note individuelle.
- **Aucun mot de passe ni clé** dans le dépôt (utiliser `.env`, déjà ignoré par Git).
- Usage de l'IA générative **à déclarer** dans `00_Equipe` (quel outil, pour quoi).
- Aucune source ni aucun résultat inventé.
- Préfixe des topics MQTT : `m2i2a/equipeXX/` (numéro d'équipe XX à compléter).
