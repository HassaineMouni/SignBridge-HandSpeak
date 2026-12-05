import statistics
import time
import wave

import whisper

MODEL_NAME = "tiny.en"    
FILES = [("voix enregistrée", "test_audio.wav"), ("audio du TTS", "tts_16k_mono.wav")]
REPEATS = 3


def wav_duration(path):
    with wave.open(path, "rb") as wf:
        return wf.getnframes() / wf.getframerate()


t0 = time.time()
model = whisper.load_model(MODEL_NAME)
print(f"Chargement du modèle Whisper ({MODEL_NAME}) : {time.time() - t0:.2f} s (non inclus dans les temps)")

for label, path in FILES:
    duration = wav_duration(path)
    times, text = [], ""
    for _ in range(REPEATS):
        t0 = time.time()
        text = model.transcribe(path, language="en", fp16=False)["text"].strip()
        times.append(time.time() - t0)
    med = statistics.median(times)
    print(f"\n--- Whisper {MODEL_NAME} : {label} ({path}) ---")
    print(f"Durée audio : {duration:.2f} s")
    print("Temps par essai : " + ", ".join(f"{t:.3f} s" for t in times))
    print(f"Temps de traitement (médiane) : {med:.3f} s (RTF = {med / duration:.2f})")
    print(f"Texte reconnu : {text}")