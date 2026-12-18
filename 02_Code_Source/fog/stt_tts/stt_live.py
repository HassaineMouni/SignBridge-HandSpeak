import csv
import json
import os
import queue
import time
import numpy as np
import paho.mqtt.client as mqtt
import sounddevice as sd
from vosk import KaldiRecognizer, Model, SetLogLevel

SetLogLevel(-1)
BROKER = os.getenv("MQTT_HOST", "broker.hivemq.com")
PORT = int(os.getenv("MQTT_PORT", "1883"))
USER = os.getenv("MQTT_USER")
PASS = os.getenv("MQTT_PASS")
PREFIX = "m2i2a/equipe26/"
TOPIC = PREFIX + "fog/text"
CLIENT_ID = "stt-fog"
MODEL_PATH = "model_en"
RATE, BLOCK = 16000, 4000  # blocs de 0,25 s
VOICE_RMS = 400  # seuil de voix : à ajuster avec DEBUG_RMS=1
DEBUG = os.getenv("DEBUG_RMS") == "1"
LOG_FILE = "stt_delays.csv"

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=CLIENT_ID)
if USER and PASS:
    client.username_pw_set(USER, PASS)
client.connect(BROKER, PORT, 60)
client.loop_start()


def publish(payload):
    msg = {"ts": int(time.time() * 1000), **payload}
    return client.publish(TOPIC, json.dumps(msg), qos=1, retain=False)


rec = KaldiRecognizer(Model(MODEL_PATH), RATE)
audio_q = queue.Queue()


def callback(indata, frames, time_info, status):
    audio_q.put(bytes(indata))


new_file = not os.path.exists(LOG_FILE)
log = open(LOG_FILE, "a", newline="", encoding="utf-8")
writer = csv.writer(log)
if new_file:
    writer.writerow(["texte", "delai_publish_ms", "delai_ack_ms"])

sent, last_voice = 0, time.time()
print("Parle dans le micro (Ctrl+C pour arrêter). Topic :", TOPIC)
try:
    with sd.RawInputStream(
        samplerate=RATE,
        blocksize=BLOCK,
        dtype="int16",
        channels=1,
        callback=callback,
    ):
        while True:
            data = audio_q.get()
            samples = np.frombuffer(data, dtype=np.int16).astype(np.float32)
            rms = float(np.sqrt(np.mean(samples**2)))
            if DEBUG:
                print(f"rms = {rms:.0f}")
            if rms > VOICE_RMS:
                last_voice = time.time()

            if rec.AcceptWaveform(data):
                text = json.loads(rec.Result()).get("text", "").strip()
                if text:
                    for w in text.split()[sent:]:
                        publish({"word": w, "final": False})
                    info = publish({"word": "", "text": text, "final": True})
                    t_pub = time.time()
                    info.wait_for_publish(timeout=5)
                    t_ack = time.time()
                    writer.writerow(
                        [
                            text,
                            f"{(t_pub - last_voice) * 1000:.0f}",
                            f"{(t_ack - last_voice) * 1000:.0f}",
                        ]
                    )
                    log.flush()
                    print(
                        f"FINAL : {text}  (publié {(t_pub - last_voice) * 1000:.0f} ms après la fin de la voix)"
                    )
                sent = 0
            else:
                words = json.loads(rec.PartialResult()).get("partial", "").split()
                for w in words[sent:]:
                    publish({"word": w, "final": False})
                    print("mot :", w)
                sent = max(sent, len(words))
except KeyboardInterrupt:
    pass
finally:
    client.loop_stop()
    client.disconnect()
    log.close()