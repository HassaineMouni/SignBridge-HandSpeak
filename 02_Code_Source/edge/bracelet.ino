
#include <Arduino.h>
#include <WiFi.h>
#include <ArduinoMqttClient.h>

// ================= WIFI =================
const char* WIFI_SSID = "Wokwi-GUEST";
const char* WIFI_PASSWORD = "";

// ================= MQTT =================
const char* MQTT_BROKER = "broker.hivemq.com";
const int MQTT_PORT = 1883;

const char* CLIENT_ID = "esp32-bracelet-warda-01";

const char* TOPIC_BRACELET_CMD =
    "m2i2a/equipe26/bracelet/cmd";

// ================= PINS =================
#define LED_PIN 2
#define BUZZER_PIN 4

// ================= OBJECTS =================
WiFiClient wifiClient;
MqttClient mqttClient(wifiClient);

// ================= TIMING =================
const unsigned long ALERT_DURATION = 2000;
const unsigned long WIFI_RETRY_INTERVAL = 5000;
const unsigned long MQTT_RETRY_INTERVAL = 5000;

// ================= VARIABLES =================
bool alertActive = false;
unsigned long alertStart = 0;

unsigned long lastWiFiAttempt = 0;
unsigned long lastMQTTAttempt = 0;

// ================= ALERT CONTROL =================
void activateBracelet() {

  digitalWrite(LED_PIN, HIGH);
  digitalWrite(BUZZER_PIN, HIGH);

  alertActive = true;
  alertStart = millis();

  Serial.println("BRACELET COMMAND RECEIVED!");
  Serial.println("BRACELET ACTIVATED!");
}

void stopBracelet() {

  digitalWrite(LED_PIN, LOW);
  digitalWrite(BUZZER_PIN, LOW);

  alertActive = false;

  Serial.println("BRACELET ALERT STOPPED.");
}

// ================= WIFI =================
void connectWiFi() {

  if (WiFi.status() == WL_CONNECTED) {
    return;
  }

  Serial.println("Connecting to WiFi...");

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD, 6);
}

// ================= MQTT =================
void connectMQTT() {

  if (mqttClient.connected()) {
    return;
  }

  if (WiFi.status() != WL_CONNECTED) {
    return;
  }

  Serial.println("Connecting to MQTT...");

  mqttClient.setId(CLIENT_ID);

  if (mqttClient.connect(MQTT_BROKER, MQTT_PORT)) {

    Serial.println("MQTT CONNECTED!");

    if (mqttClient.subscribe(TOPIC_BRACELET_CMD, 1)) {
      Serial.println("Subscribed to BRACELET CMD topic!");
    } else {
      Serial.println("Subscription failed!");
    }

  } else {

    Serial.print("MQTT Error: ");
    Serial.println(mqttClient.connectError());
  }
}

// ================= MQTT MESSAGE =================
void onMqttMessage(int messageSize) {

  String topic = mqttClient.messageTopic();
  String payload = "";

  while (mqttClient.available()) {
    payload += (char)mqttClient.read();
  }

  Serial.println();
  Serial.println("===== MQTT MESSAGE =====");

  Serial.print("Topic: ");
  Serial.println(topic);

  Serial.print("Payload: ");
  Serial.println(payload);

  if (topic == TOPIC_BRACELET_CMD &&
      payload.indexOf("\"pattern\":\"short\"") >= 0) {

    activateBracelet();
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

  Serial.println("============================");
  Serial.println("SIGNBRIDGE - BRACELET ESP32");
  Serial.println("MQTT ALERT SYSTEM");
  Serial.println("============================");

  connectWiFi();
}

// ================= LOOP =================
void loop() {

  // WiFi connection and reconnection
  if (WiFi.status() != WL_CONNECTED) {

    if (millis() - lastWiFiAttempt >= WIFI_RETRY_INTERVAL) {

      lastWiFiAttempt = millis();
      connectWiFi();
    }

  } else {

    // MQTT connection and reconnection
    if (!mqttClient.connected()) {

      if (millis() - lastMQTTAttempt >= MQTT_RETRY_INTERVAL) {

        lastMQTTAttempt = millis();
        connectMQTT();
      }

    } else {

      mqttClient.poll();
    }
  }

  // Stop alert after 2 seconds
  if (alertActive &&
      millis() - alertStart >= ALERT_DURATION) {

    stopBracelet();
  }

  delay(10);
}

