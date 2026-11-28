# Essais STT et TTS sur PC (Jalon 2)

Deux scripts qui testent la synthèse vocale (TTS, Windows SAPI5) et la
reconnaissance vocale (STT, Vosk) hors ligne, et mesurent les temps de traitement.

## Fichiers

- `convert_audio.py` : convertit `Recording.m4a` en `test_audio.wav` (WAV mono, 16 bits, 16 kHz) avec ffmpeg.
- `test_stt_tts.py` : mesure le TTS et le STT (médiane de 3 essais).

## Prérequis

- Windows (le TTS utilise SAPI5), Python 3 et ffmpeg : `winget install Gyan.FFmpeg`
- Modèle Vosk anglais, à télécharger sur https://alphacephei.com/vosk/models et à décompresser
  dans un dossier nommé `model_en` (non inclus dans le dépôt, car trop lourd).
- Un enregistrement de ta voix nommé `Recording.m4a` dans ce dossier.

## Installation

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## Lancement

```
python convert_audio.py
python test_stt_tts.py
```

## Résultats (médiane de 3 essais)

| Test | Durée audio | Temps | RTF |
|---|---|---|---|
| TTS (SAPI5) | 6,38 s | 0,064 s | 0,01 |
| STT Vosk, voix enregistrée | 6,06 s | 1,183 s | 0,20 |
| STT Vosk, audio du TTS | 6,38 s | 1,110 s | 0,17 |

RTF = temps de traitement / durée de l'audio (inférieur à 1 : plus rapide que le temps réel).
Le chargement du modèle Vosk (2,42 s) n'est pas inclus.

## Limites

- Windows uniquement. Whisper n'a pas été testé.
- `pyttsx3` (`save_to_file`) bloquait sur ce PC : on appelle SAPI5 directement.