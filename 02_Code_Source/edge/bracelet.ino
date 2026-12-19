
#include <Arduino.h>
#include <WiFi.h>
#include <ArduinoMqttClient.h>

// ================= WIFI =================
const char* WIFI_SSID = "Wokwi-GUEST";
const char* WIFI_PASSWORD = "";

// ================= MQTT =================
const char* MQTT_BROKER = "broker.hivemq.com";
const int MQTT_PORT = 1883;

const char* CLIENT_ID = "esp32-bracelet";

// Topic الذي يرسل إليه ESP32 الرئيسي أمر السوار
const char* TOPIC_BRACELET_CMD =
    "m2i2a/equipe26/bracelet/cmd";

// ================= PINS =================
#define LED_PIN 2
#define BUZZER_PIN 4

// ================= OBJECTS =================
WiFiClient wifiClient;
MqttClient mqttClient(wifiClient);

// ================= VARIABLES =================
bool alertActive = false;
unsigned long alertStart = 0;

const unsigned long ALERT_DURATION = 2000;

// ================= WIFI CONNECTION =================
void connectWiFi() {

  Serial.println("Connecting to WiFi...");

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD, 6);

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  Serial.println();
  Serial.println("WIFI CONNECTED!");
  Serial.print("IP: ");
  Serial.println(WiFi.localIP());
}

// ================= MQTT CONNECTION =================
void connectMQTT() {

  while (!mqttClient.connected()) {

    mqttClient.setId(CLIENT_ID);

    Serial.println("Connecting to MQTT...");

    if (mqttClient.connect(MQTT_BROKER, MQTT_PORT)) {

      Serial.println("MQTT CONNECTED!");

      mqttClient.subscribe(TOPIC_BRACELET_CMD, 1);

      Serial.println("Subscribed to BRACELET CMD topic!");

    } else {

      Serial.print("MQTT Error: ");
      Serial.println(mqttClient.connectError());

      delay(2000);
    }
  }
}

// ================= MESSAGE RECEIVER =================
void onMqttMessage(int messageSize) {

  String topic = mqttClient.messageTopic();
  String payload = "";

  while (mqttClient.available()) {
    payload += (char)mqttClient.read();
  }

  Serial.println("\n===== MQTT MESSAGE =====");

  Serial.print("Topic: ");
  Serial.println(topic);

  Serial.print("Payload: ");
  Serial.println(payload);

  // استقبال أمر تشغيل السوار
  if (topic == TOPIC_BRACELET_CMD &&
      payload.indexOf("\"pattern\":\"short\"") >= 0) {

    Serial.println("BRACELET COMMAND RECEIVED!");
    Serial.println("BRACELET ACTIVATED!");

    digitalWrite(LED_PIN, HIGH);
    digitalWrite(BUZZER_PIN, HIGH);

    alertActive = true;
    alertStart = millis();
  }
}

// ================= SETUP =================
void setup() {

  Serial.begin(115200);
  delay(1000);

  pinMode(LED_PIN, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);

  digitalWrite(LED_PIN, LOW);
  digitalWrite(BUZZER_PIN, LOW);

  mqttClient.onMessage(onMqttMessage);

  connectWiFi();
  connectMQTT();

  Serial.println("========================");
  Serial.println("SIGNBRIDGE BRACELET READY");
  Serial.println("========================");
}

// ================= LOOP =================
void loop() {

  if (WiFi.status() != WL_CONNECTED) {
    connectWiFi();
  }

  if (!mqttClient.connected()) {
    connectMQTT();
  }

  mqttClient.poll();

  // إيقاف LED و Buzzer بعد ثانيتين
  if (alertActive &&
      millis() - alertStart >= ALERT_DURATION) {

    digitalWrite(LED_PIN, LOW);
    digitalWrite(BUZZER_PIN, LOW);

    alertActive = false;

    Serial.println("BRACELET ALERT STOPPED.");
  }

  delay(10);
}
