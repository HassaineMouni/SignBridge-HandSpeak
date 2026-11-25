
#include <Arduino.h>
#include <WiFi.h>
#include <Wire.h>
#include <ArduinoMqttClient.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_Sensor.h>

#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <freertos/queue.h>
#include <freertos/semphr.h>
#include <freertos/timers.h>

// ================= WIFI =================

const char* WIFI_SSID = "Wokwi-GUEST";
const char* WIFI_PASSWORD = "";

// ================= MQTT =================

const char* MQTT_BROKER = "broker.hivemq.com";
const int MQTT_PORT = 1883;

const char* CLIENT_ID = "esp32-box-warda-test";

const char* TOPIC_SENSORS =
    "m2i2a/equipe26/edge/sensors";

const char* TOPIC_ALERT =
    "m2i2a/equipe26/edge/alert";

WiFiClient wifiClient;
MqttClient mqttClient(wifiClient);

// ================= CAPTEURS =================

#define MIC_PIN 34
#define LIGHT_PIN 35

#define ADC_MAX 4095.0f
#define SPEECH_THRESHOLD 0.5f

Adafruit_MPU6050 mpu;
bool mpuReady = false;

// ================= STRUCTURES =================

struct Sample {
    int mic;
    int light;
    float accelX;
};

struct EventData {
    int mic;
    int light;
    float accelX;

    float micNorm;
    float lightNorm;
    float level;

    bool speech;
    bool alertChanged;
};

// ================= FREERTOS =================

QueueHandle_t qRaw;
QueueHandle_t qEvt;

SemaphoreHandle_t serialMutex;

TaskHandle_t comTaskHandle = NULL;

TimerHandle_t publishTimer = NULL;

// ================= VARIABLES =================

bool previousSpeech = false;

EventData latestData;
bool dataAvailable = false;

bool pendingAlert = false;
float pendingAlertLevel = 0.0f;

// ================= SERIAL PROTEGE =================

void printSerial(const char* message) {

    if (serialMutex != NULL) {
        xSemaphoreTake(serialMutex, portMAX_DELAY);
        Serial.println(message);
        xSemaphoreGive(serialMutex);
    }
}

// ================= WIFI =================

bool connectWiFi() {

    if (WiFi.status() == WL_CONNECTED) {
        return true;
    }

    printSerial("Connexion Wi-Fi...");

    WiFi.mode(WIFI_STA);

    // Canal 6 pour Wokwi
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD, 6);

    int attempts = 0;

    while (WiFi.status() != WL_CONNECTED && attempts < 40) {
        vTaskDelay(pdMS_TO_TICKS(500));
        attempts++;
    }

    if (WiFi.status() == WL_CONNECTED) {

        printSerial("Wi-Fi CONNECTE !");

        Serial.print("Adresse IP : ");
        Serial.println(WiFi.localIP());

        return true;
    }

    printSerial("Echec Wi-Fi.");

    return false;
}

// ================= MQTT =================

bool connectMQTT() {

    if (mqttClient.connected()) {
        return true;
    }

    if (WiFi.status() != WL_CONNECTED) {
        return false;
    }

    mqttClient.setId(CLIENT_ID);

    printSerial("Connexion MQTT...");

    if (mqttClient.connect(MQTT_BROKER, MQTT_PORT)) {

        printSerial("MQTT CONNECTE !");
        return true;
    }

    Serial.print("Erreur MQTT : ");
    Serial.println(mqttClient.connectError());

    return false;
}

// ================= TASK 1 : ACQUISITION =================
// Priorite 3 - Periode 100 ms

void taskAcquisition(void* parameter) {

    Sample sample;

    TickType_t lastWakeTime = xTaskGetTickCount();

    printSerial("TASK ACQUISITION DEMARREE - Priorite 3");

    while (true) {

        sample.mic = analogRead(MIC_PIN);
        sample.light = analogRead(LIGHT_PIN);

        if (mpuReady) {

            sensors_event_t accel, gyro, temp;

            mpu.getEvent(&accel, &gyro, &temp);

            sample.accelX = accel.acceleration.x;

        } else {

            sample.accelX = 0.0f;
        }

        xQueueSend(qRaw, &sample, portMAX_DELAY);

        if (serialMutex != NULL) {

            xSemaphoreTake(serialMutex, portMAX_DELAY);

            Serial.print("MIC: ");
            Serial.print(sample.mic);

            Serial.print(" | LIGHT: ");
            Serial.print(sample.light);

            Serial.print(" | ACCEL X: ");
            Serial.println(sample.accelX, 2);

            xSemaphoreGive(serialMutex);
        }

        vTaskDelayUntil(
            &lastWakeTime,
            pdMS_TO_TICKS(100)
        );
    }
}

// ================= TASK 2 : DETECTION =================
// Priorite 2 - Moyenne glissante sur 5 mesures

void taskDetection(void* parameter) {

    Sample sample;
    EventData event;

    float micBuffer[5] = {0};

    float sum = 0.0f;

    int index = 0;
    int count = 0;

    printSerial("TASK DETECTION DEMARREE - Priorite 2");

    while (true) {

        if (xQueueReceive(qRaw, &sample, portMAX_DELAY) == pdTRUE) {

            // Normalisation entre 0 et 1
            event.micNorm = (float)sample.mic / ADC_MAX;
            event.lightNorm = (float)sample.light / ADC_MAX;

            // Moyenne glissante sur 5 mesures
            sum -= micBuffer[index];

            micBuffer[index] = event.micNorm;

            sum += micBuffer[index];

            index = (index + 1) % 5;

            if (count < 5) {
                count++;
            }

            event.level = sum / count;

            event.mic = sample.mic;
            event.light = sample.light;
            event.accelX = sample.accelX;

            // Detection de parole
            event.speech = (event.level > SPEECH_THRESHOLD);

            event.alertChanged =
                (event.speech != previousSpeech);

            previousSpeech = event.speech;

            xQueueSend(qEvt, &event, portMAX_DELAY);

            if (event.alertChanged) {

                if (event.speech) {
                    printSerial("ALERTE : PAROLE DETECTEE !");
                } else {
                    printSerial("Retour a la situation normale.");
                }
            }
        }
    }
}

// ================= TIMER CALLBACK =================

void timerCallback(TimerHandle_t timer) {

    if (comTaskHandle != NULL) {
        xTaskNotifyGive(comTaskHandle);
    }
}

// ================= MQTT SENSORS =================

void publishSensors(EventData data) {

    if (!mqttClient.connected()) {
        return;
    }

    if (mqttClient.beginMessage(TOPIC_SENSORS, false, 0)) {

        mqttClient.print("{\"dev\":\"");
        mqttClient.print(CLIENT_ID);

        mqttClient.print("\",\"mic\":");
        mqttClient.print(data.mic);

        mqttClient.print(",\"light\":");
        mqttClient.print(data.light);

        mqttClient.print(",\"accelX\":");
        mqttClient.print(data.accelX, 2);

        mqttClient.print(",\"micNorm\":");
        mqttClient.print(data.micNorm, 3);

        mqttClient.print(",\"lightNorm\":");
        mqttClient.print(data.lightNorm, 3);

        mqttClient.print(",\"level\":");
        mqttClient.print(data.level, 3);

        mqttClient.print(",\"speech\":");
        mqttClient.print(data.speech ? "true" : "false");

        mqttClient.print("}");

        if (mqttClient.endMessage() == 1) {
            printSerial("MQTT : SENSORS PUBLIES.");
        } else {
            printSerial("Erreur publication sensors.");
        }

    } else {
        printSerial("Erreur beginMessage sensors.");
    }
}

// ================= MQTT ALERT =================

void publishAlert(float level) {

    if (!mqttClient.connected()) {
        return;
    }

    if (mqttClient.beginMessage(TOPIC_ALERT, false, 0)) {

        mqttClient.print("{\"dev\":\"");
        mqttClient.print(CLIENT_ID);

        mqttClient.print("\",\"speech\":true,\"level\":");
        mqttClient.print(level, 3);

        mqttClient.print("}");

        if (mqttClient.endMessage() == 1) {
            printSerial("ALERTE MQTT ENVOYEE !");
        } else {
            printSerial("Echec publication ALERT.");
        }

    } else {
        printSerial("Erreur beginMessage ALERT.");
    }
}

// ================= TASK 3 : COMMUNICATION =================
// Priorite 1 - Publication periodique

void taskCommunication(void* parameter) {

    EventData event;

    unsigned long lastWiFiAttempt = 0;
    unsigned long lastMQTTAttempt = 0;

    printSerial("TASK COMMUNICATION DEMARREE - Priorite 1");

    while (true) {

        // Recuperation des evenements
        while (xQueueReceive(qEvt, &event, 0) == pdTRUE) {

            latestData = event;
            dataAvailable = true;

            if (event.speech && event.alertChanged) {
                pendingAlert = true;
                pendingAlertLevel = event.level;
            }
        }

        // Reconnexion Wi-Fi
        if (WiFi.status() != WL_CONNECTED) {

            if (millis() - lastWiFiAttempt >= 5000) {
                lastWiFiAttempt = millis();
                connectWiFi();
            }

            vTaskDelay(pdMS_TO_TICKS(100));
            continue;
        }

        // Reconnexion MQTT
        if (!mqttClient.connected()) {

            if (millis() - lastMQTTAttempt >= 3000) {
                lastMQTTAttempt = millis();
                connectMQTT();
            }

            vTaskDelay(pdMS_TO_TICKS(100));
            continue;
        }

        mqttClient.poll();

        // Envoi de l'alerte
        if (pendingAlert) {
            publishAlert(pendingAlertLevel);
            pendingAlert = false;
        }

        // Attente du timer 1 seconde
        if (ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(50)) > 0) {

            if (dataAvailable && mqttClient.connected()) {
                publishSensors(latestData);
            }
        }
    }
}

// ================= SETUP =================

void setup() {

    Serial.begin(115200);
    delay(1000);

    Serial.println();
    Serial.println("===== SIGNBRIDGE ESP32 =====");

    analogReadResolution(12);

    Wire.begin(21, 22);

    // Initialisation MPU6050
    if (mpu.begin()) {

        mpuReady = true;

        Serial.println("MPU6050 initialise !");

    } else {

        mpuReady = false;

        Serial.println("ERREUR : MPU6050 non detecte !");
    }

    if (mpuReady) {

        mpu.setAccelerometerRange(MPU6050_RANGE_8_G);
        mpu.setGyroRange(MPU6050_RANGE_500_DEG);
        mpu.setFilterBandwidth(MPU6050_BAND_21_HZ);
    }

    // Creation queues
    qRaw = xQueueCreate(10, sizeof(Sample));
    qEvt = xQueueCreate(10, sizeof(EventData));

    // Creation mutex
    serialMutex = xSemaphoreCreateMutex();

    if (qRaw == NULL || qEvt == NULL || serialMutex == NULL) {

        Serial.println("ERREUR creation FreeRTOS !");

        while (true) {
            delay(1000);
        }
    }

    // Creation des trois taches FreeRTOS

    BaseType_t result1 = xTaskCreate(
        taskAcquisition,
        "Acquisition",
        4096,
        NULL,
        3,
        NULL
    );

    BaseType_t result2 = xTaskCreate(
        taskDetection,
        "Detection",
        4096,
        NULL,
        2,
        NULL
    );

    BaseType_t result3 = xTaskCreate(
        taskCommunication,
        "Communication",
        8192,
        NULL,
        1,
        &comTaskHandle
    );

    if (result1 != pdPASS ||
        result2 != pdPASS ||
        result3 != pdPASS) {

        Serial.println("ERREUR creation des taches !");

        while (true) {
            delay(1000);
        }
    }

    // Timer logiciel periodique : 1 seconde
    publishTimer = xTimerCreate(
        "PublishTimer",
        pdMS_TO_TICKS(1000),
        pdTRUE,
        NULL,
        timerCallback
    );

    if (publishTimer == NULL) {

        Serial.println("ERREUR creation timer !");

        while (true) {
            delay(1000);
        }
    }

    if (xTimerStart(publishTimer, 0) != pdPASS) {
        Serial.println("ERREUR demarrage timer !");
    }

    Serial.println("3 TACHES FREERTOS DEMARREES !");
    Serial.println("TIMER 1 SECONDE DEMARRE !");
}

// ================= LOOP =================

void loop() {
    vTaskDelay(pdMS_TO_TICKS(1000));
}
