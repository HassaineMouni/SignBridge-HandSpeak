# Services de parole STT et TTS — SignBridge (Jalon 2 & Jalon 3)

Ce dossier contient les essais hors ligne du **Jalon 2** (SAPI5, Vosk, Whisper) et les services temps réel connectés à MQTT (`m2i2a/equipe26/`) pour le **Jalon 3** (chaîne A : `fog/word` → TTS ; chaîne B : micro → Vosk → `fog/text`, QoS 1, `retain` désactivé).

---

## Fichiers

### Jalon 2 (essais hors ligne)
- `test_convert_audio.py` : convertit `Recording.m4a` en `test_audio.wav` (WAV mono, 16 bits, 16 kHz) avec `ffmpeg`.
- `test_stt_tts.py` : mesure le TTS (SAPI5) et le STT (Vosk) sur fichier/texte (médiane de 3 essais).
- `test_whisper.py` : essai comparatif hors ligne avec Whisper (`tiny.en`).

### Jalon 3 (services MQTT & utilitaires)
- `tts_speaker.py` : écoute `m2i2a/equipe26/fog/word` (QoS 1) et lit chaque mot à voix haute via SAPI5 (`comtypes`), anti-répétition (`REPEAT_DELAY = 2.0 s`), journalisation dans `tts_delays.csv`.
- `stt_live.py` : capture le micro (16 kHz PCM), transcrit avec Vosk (`model_en/`, ignoré par Git) et publie mots partiels + phrase finale sur `m2i2a/equipe26/fog/text` (QoS 1), journalisation dans `stt_delays.csv`.
- `listen.py` : utilitaire de debug qui s'abonne à `m2i2a/equipe26/#` en respectant `MQTT_HOST` et `MQTT_PORT`.
- `send_word.py` : utilitaire de test qui publie des mots simulés sur `m2i2a/equipe26/fog/word` sans le script de vision.
- `summarize.py` : calcule les statistiques (`n`, médiane, moyenne, écart-type, max) des CSV (`tts_delays.csv`, `stt_delays.csv`).

---

## Installation

```powershell
pip install -r requirements.txt

## Variables d'environnement (broker)

```powershell
$env:MQTT_HOST = "broker.hivemq.com"   # puis l'adresse du broker sécurisé
$env:MQTT_PORT = "1883"
$env:MQTT_USER = "stt"                 # ou "tts" selon le service (ACL Mosquitto)
$env:MQTT_PASS = "..."                 # ne jamais écrire le mot de passe dans le dépôt
