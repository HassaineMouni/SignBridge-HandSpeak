import json
import os
import statistics
import time
import wave
from math import gcd

import comtypes.client
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from vosk import Model, KaldiRecognizer, SetLogLevel

# --- Configuration ---
VOSK_MODEL_PATH = "model_en"
REAL_VOICE_WAV = "test_audio.wav"      # created by convert_audio.py
TTS_WAV = "raw_tts.wav"
TTS_16K_WAV = "tts_16k_mono.wav"
SAMPLE_TEXT = "Hello, welcome to SignBridge, the real-time translation system."
REPEATS = 3

SetLogLevel(-1)   # hide Vosk logs


def wav_duration(path):
    with wave.open(path, "rb") as wf:
        return wf.getnframes() / wf.getframerate()


def to_16k_mono(src, dst):
    data, sr = sf.read(src, dtype="float32")
    if data.ndim > 1:
        data = data.mean(axis=1)
    if sr != 16000:
        g = gcd(sr, 16000)
        data = resample_poly(data, 16000 // g, sr // g)
    data = np.clip(data, -1.0, 1.0)
    sf.write(dst, (data * 32767).astype(np.int16), 16000, subtype="PCM_16")
    return dst


def synth_to_wav(text, wav_path, rate=-2):
    """Windows SAPI5 (le moteur utilisé par pyttsx3), appel synchrone."""
    speaker = comtypes.client.CreateObject("SAPI.SpVoice")
    stream = comtypes.client.CreateObject("SAPI.SpFileStream")
    stream.Open(os.path.abspath(wav_path), 3)   # 3 = créer le fichier en écriture
    speaker.AudioOutputStream = stream
    speaker.Rate = rate                         # -2 ≈ 160 mots/min (approximatif)
    speaker.Speak(text)                         # rend la main quand le fichier est écrit
    stream.Close()


def measure_tts(text):
    print("\n--- 1. Test TTS (Windows SAPI5, hors ligne, synthèse vers WAV) ---")
    times = []
    for _ in range(REPEATS):
        if os.path.exists(TTS_WAV):
            os.remove(TTS_WAV)
        t0 = time.time()
        synth_to_wav(text, TTS_WAV)
        times.append(time.time() - t0)
    duration = wav_duration(TTS_WAV)
    med = statistics.median(times)
    print(f"Texte ({len(text)} caractères) : {text}")
    print(f"Durée audio : {duration:.2f} s")
    print("Temps par essai : " + ", ".join(f"{t:.3f} s" for t in times))
    print(f"Temps de traitement TTS (médiane) : {med:.3f} s (RTF = {med / duration:.2f})")


def measure_vosk(model, wav_path, label):
    print(f"\n--- STT Vosk : {label} ({wav_path}) ---")
    with wave.open(wav_path, "rb") as wf:
        ch, width, rate = wf.getnchannels(), wf.getsampwidth(), wf.getframerate()
    if ch != 1 or width != 2 or rate != 16000:
        print("[Erreur] Il faut un WAV mono, 16 bits, 16 kHz.")
        return
    duration = wav_duration(wav_path)
    times, transcript = [], ""
    for _ in range(REPEATS):
        wf = wave.open(wav_path, "rb")
        rec = KaldiRecognizer(model, rate)
        parts = []
        t0 = time.time()
        while True:
            data = wf.readframes(4000)
            if len(data) == 0:
                break
            if rec.AcceptWaveform(data):
                parts.append(json.loads(rec.Result()).get("text", ""))
        parts.append(json.loads(rec.FinalResult()).get("text", ""))
        times.append(time.time() - t0)
        wf.close()
        transcript = " ".join(p for p in parts if p).strip()
    med = statistics.median(times)
    print(f"Durée audio : {duration:.2f} s")
    print("Temps par essai : " + ", ".join(f"{t:.3f} s" for t in times))
    print(f"Temps de traitement STT (médiane) : {med:.3f} s (RTF = {med / duration:.2f})")
    print(f"Texte reconnu : {transcript}")


if __name__ == "__main__":
    measure_tts(SAMPLE_TEXT)

    if not os.path.exists(VOSK_MODEL_PATH):
        raise SystemExit(f"[Erreur] Dossier modèle introuvable : {VOSK_MODEL_PATH}")
    t0 = time.time()
    model = Model(VOSK_MODEL_PATH)
    print(f"\nChargement du modèle Vosk : {time.time() - t0:.2f} s (non inclus dans les temps STT)")

    if os.path.exists(REAL_VOICE_WAV):
        measure_vosk(model, REAL_VOICE_WAV, "voix enregistrée")
    else:
        print(f"\n[Info] {REAL_VOICE_WAV} absent : lance d'abord convert_audio.py")
    measure_vosk(model, to_16k_mono(TTS_WAV, TTS_16K_WAV), "audio du TTS")