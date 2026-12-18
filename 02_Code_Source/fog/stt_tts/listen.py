import os
import paho.mqtt.client as mqtt

BROKER = os.getenv("MQTT_HOST", "broker.hivemq.com")
PORT = int(os.getenv("MQTT_PORT", "1883"))
USER = os.getenv("MQTT_USER")
PASS = os.getenv("MQTT_PASS")

c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="listen-test")
if USER and PASS:
    c.username_pw_set(USER, PASS)


def on_connect(client, userdata, flags, reason_code, properties):
    print("Connected:", reason_code)
    if reason_code == 0:
        client.subscribe("m2i2a/equipe26/#", qos=1)


c.on_connect = on_connect
c.on_message = lambda cl, u, m: print(m.topic, m.payload.decode(errors="replace"))
c.connect(BROKER, PORT, 60)
c.loop_forever()