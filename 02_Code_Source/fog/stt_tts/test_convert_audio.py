import shutil
import subprocess
import wave
from math import gcd

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

INPUT_M4A = "Recording.m4a"   # change to your actual filename
OUTPUT_WAV = "test_audio.wav"
TARGET_SR = 16000


def convert_with_ffmpeg(src, dst):
    cmd = ["ffmpeg", "-y", "-i", src, "-ac", "1", "-ar", str(TARGET_SR),
           "-sample_fmt", "s16", dst]
    subprocess.run(cmd, check=True, capture_output=True)


def convert_with_soundfile(src, dst):
    data, sr = sf.read(src, dtype="float32")
    if data.ndim > 1:
        data = data.mean(axis=1)                  # mix to mono
    if sr != TARGET_SR:
        g = gcd(sr, TARGET_SR)
        data = resample_poly(data, TARGET_SR // g, sr // g)   # filtered resampling
    data = np.clip(data, -1.0, 1.0)
    sf.write(dst, (data * 32767).astype(np.int16), TARGET_SR, subtype="PCM_16")


def check_wav(path):
    with wave.open(path, "rb") as wf:
        ch, width, rate = wf.getnchannels(), wf.getsampwidth(), wf.getframerate()
        duration = wf.getnframes() / rate
    print(f"{path} : {ch} canal, {width * 8} bits, {rate} Hz, durée {duration:.2f} s")
    if ch != 1 or width != 2 or rate != TARGET_SR:
        raise ValueError("Format incorrect : Vosk veut du WAV mono, 16 bits, 16 kHz.")


if __name__ == "__main__":
    try:
        if shutil.which("ffmpeg"):
            print("Conversion avec ffmpeg...")
            convert_with_ffmpeg(INPUT_M4A, OUTPUT_WAV)
        else:
            print("ffmpeg introuvable, essai avec soundfile (ne lit pas le .m4a)...")
            convert_with_soundfile(INPUT_M4A, OUTPUT_WAV)
        check_wav(OUTPUT_WAV)
        print(f"Fichier {OUTPUT_WAV} prêt.")
    except Exception as e:
        print(f"Erreur : {e}")
        print("Pour un .m4a, installe ffmpeg : winget install Gyan.FFmpeg")
        print("Puis ferme et rouvre le terminal, et relance le script.")