import csv
import json
import os
import queue
import time

import comtypes.client
import paho.mqtt.client as mqtt

BROKER = os.getenv("MQTT_HOST", "broker.hivemq.com")   
PORT = int(os.getenv("MQTT_PORT", "1883"))
USER, PASS = os.getenv("MQTT_USER"), os.getenv("MQTT_PASS")
PREFIX = "m2i2a/equipe26/"
TOPIC = PREFIX + "fog/word"
CLIENT_ID = "tts-fog"
REPEAT_DELAY = 2.0
LOG_FILE = "tts_delays.csv"

q = queue.Queue()
last_spoken = {}


def on_connect(client, userdata, flags, reason_code, properties):
    print("MQTT connecté :", reason_code)
    client.subscribe(TOPIC, qos=1)


def on_message(client, userdata, msg):
    t_recv = time.time()
    try:
        data = json.loads(msg.payload)
        word = str(data["word"]).strip()
    except (ValueError, KeyError):
        print("Message ignoré :", msg.payload)
        return
    q.put((word, t_recv, data.get("ts")))      # on ne parle pas dans le thread réseau

voice = comtypes.client.CreateObject("SAPI.SpVoice")   
voice.Volume = 0                                      
voice.Speak("a", 0)                                   
voice.Volume = 100                                     
new_file = not os.path.exists(LOG_FILE)            
log = open(LOG_FILE, "a", newline="", encoding="utf-8")
writer = csv.writer(log)
if new_file:
    writer.writerow(["mot", "age_message_ms", "delai_appel_voix_ms"])

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=CLIENT_ID)
if USER:
    client.username_pw_set(USER, PASS)
client.on_connect = on_connect
client.on_message = on_message
client.connect(BROKER, PORT, 60)
client.loop_start()

print("En attente de mots sur", TOPIC, "(Ctrl+C pour arrêter)")
try:
    while True:
        word, t_recv, ts = q.get()
        now = time.time()
        if word in last_spoken and now - last_spoken[word] < REPEAT_DELAY:
            continue
        last_spoken[word] = now
        voice.Speak(word, 1)                                   # 1 = asynchrone
        delay_ms = (time.time() - t_recv) * 1000
        age_ms = f"{t_recv * 1000 - ts:.0f}" if isinstance(ts, (int, float)) else ""
        writer.writerow([word, age_ms, f"{delay_ms:.0f}"])
        log.flush()
        print(f"{word} : voix lancée {delay_ms:.0f} ms après réception")
        voice.WaitUntilDone(10000)
except KeyboardInterrupt:
    pass
finally:
    client.loop_stop()
    client.disconnect()
    log.close()