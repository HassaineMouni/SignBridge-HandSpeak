# Services de parole STT et TTS — SignBridge (Jalon 2 & Jalon 3)

Ce dossier contient les essais hors ligne du **Jalon 2** (SAPI5, Vosk, Whisper) et les services temps réel connectés à MQTT pour le **Jalon 3** (chaîne A : `fog/word` → TTS ; chaîne B : micro → Vosk → `fog/text`, QoS 1).

## Fichiers

### Jalon 2 (essais hors ligne)
- `test_convert_audio.py` : convertit `Recording.m4a` en `test_audio.wav` (WAV mono, 16 bits, 16 kHz) avec `ffmpeg`.
- `test_stt_tts.py` : mesure le TTS (SAPI5) et le STT (Vosk) sur fichier/texte (médiane de 3 essais).
- `test_whisper.py` : essai comparatif hors ligne avec Whisper (`tiny.en`).

### Jalon 3 (services MQTT)
- `tts_speaker.py` : écoute `fog/word` et lit les mots à voix haute via SAPI5 (`tts_delays.csv`).
- `stt_live.py` : capture le micro, transcrit avec Vosk (`model_en/`, ignoré par Git) et publie sur `fog/text` (`stt_delays.csv`).
- `listen.py` : utilitaire de debug qui affiche les messages `m2i2a/equipe26/#`.
- `send_word.py` : utilitaire de test qui publie des mots sur `fog/word`.
- `summarize.py` : calcule les statistiques (`n`, médiane, moyenne, écart-type, max) des CSV.

## Variables d'environnement (broker)

```powershell
$env:MQTT_HOST = "broker.hivemq.com"   # puis l'adresse du broker sécurisé
$env:MQTT_PORT = "1883"
$env:MQTT_USER = "stt"                 # ou "tts" selon le service (ACL Mosquitto)
$env:MQTT_PASS = "..."                 # ne jamais écrire le mot de passe dans le dépôt