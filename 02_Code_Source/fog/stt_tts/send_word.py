import json
import os
import sys
import time
import paho.mqtt.client as mqtt

BROKER = os.getenv("MQTT_HOST", "broker.hivemq.com")
PORT = int(os.getenv("MQTT_PORT", "1883"))
USER = os.getenv("MQTT_USER")
PASS = os.getenv("MQTT_PASS")
PREFIX = "m2i2a/equipe26/"

words = sys.argv[1:] or ["hello","yes","help","thanks","water","please","sorry","stop","eat","home","friend"]
c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="test-send")
if USER and PASS:
    c.username_pw_set(USER, PASS)
c.connect(BROKER, PORT, 60)
c.loop_start()

for w in words:
    msg = {"ts": int(time.time() * 1000), "word": w, "conf": 0.9}
    c.publish(PREFIX + "fog/word", json.dumps(msg), qos=1, retain=False).wait_for_publish()
    print("envoyé :", w)
    time.sleep(3)

c.loop_stop()
c.disconnect()