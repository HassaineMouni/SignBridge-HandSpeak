
#include <Arduino.h>
#include <math.h>
#include <WiFi.h>
#include <Wire.h>
#include <ArduinoMqttClient.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_Sensor.h>

#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <freertos/queue.h>
#include <freertos/semphr.h>

#include "model_edge_24.h"
#include "test_data_24.h"

// =====================================================
// PYTHON REFERENCE PREDICTIONS
// =====================================================

static const int TEST_PY_PRED[100] = {
    9, 21, 15, 10, 9, 17, 3, 7, 3, 15,
    4, 22, 8, 18, 7, 15, 19, 4, 19, 22,
    4, 20, 19, 3, 3, 18, 23, 4, 16, 3,
    5, 11, 16, 11, 11, 6, 20, 16, 14, 17,
    22, 19, 11, 8, 9, 10, 14, 1, 16, 5,
    14, 20, 15, 7, 9, 10, 20, 10, 15, 16,
    8, 7, 16, 2, 14, 15, 22, 2, 5, 2,
    21, 16, 1, 18, 15, 9, 20, 22, 7, 1,
    2, 10, 21, 8, 6, 18, 13, 15, 10, 16,
    8, 7, 16, 3, 15, 7, 2, 12, 9, 19
};

// =====================================================
// 1. CONFIGURATION
// =====================================================

#define WIFI_SSID "Wokwi-GUEST"
#define WIFI_PASSWORD ""

const char* MQTT_BROKER = "broker.hivemq.com";
const int MQTT_PORT = 1883;

const char* MQTT_CLIENT_ID = "esp32-box-warda-test";

const char* TOPIC_SENSORS =
    "m2i2a/equipe26/edge/sensors";

const char* TOPIC_ALERT =
    "m2i2a/equipe26/edge/alert";

const char* TOPIC_EDGE_WORD =
    "m2i2a/equipe26/edge/word";

#define MIC_PIN 34
#define LIGHT_PIN 35
#define LED_LOCAL_PIN 18

#define SEUIL_HAUT 0.55f
#define SEUIL_BAS 0.45f

#define MOVING_AVG_SIZE 5

#define ACQUISITION_PERIOD_MS 100
#define SENSOR_PERIOD_MS 1000

// =====================================================
// 2. WIFI RECONNECTION CONFIGURATION
// =====================================================

#define WIFI_RETRY_INTERVAL_MS 5000
#define WIFI_CONNECT_TIMEOUT_MS 15000

bool wifiConnecting = false;
uint32_t wifiConnectStart = 0;

// =====================================================
// 3. OBJECTS
// =====================================================

WiFiClient wifiClient;
MqttClient mqttClient(wifiClient);

Adafruit_MPU6050 mpu;
bool mpuReady = false;

Eloquent::ML::Port::RandomForest edgeModel;

// =====================================================
// 4. STRUCTURES
// =====================================================

struct Sample {
    int mic;
    int light;
    float accelX;
    uint32_t timestampMs;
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

    uint32_t timestampMs;
};

struct InferenceResult {
    int idx;
    int cls;
    int expected;

    uint32_t inferenceTimeUs;
    uint32_t timestampMs;
};

// =====================================================
// 5. QUEUES AND MUTEX
// =====================================================

QueueHandle_t qRaw;
QueueHandle_t qEvt;
QueueHandle_t qInference;
QueueHandle_t qAlerts;

SemaphoreHandle_t serialMutex;

// =====================================================
// 6. COUNTERS
// =====================================================

volatile uint32_t rawSent = 0;
volatile uint32_t rawReceived = 0;

volatile uint32_t eventSent = 0;
volatile uint32_t eventReceived = 0;

volatile uint32_t inferenceSent = 0;
volatile uint32_t inferencePublished = 0;

volatile uint32_t alertsQueued = 0;
volatile uint32_t alertsPublished = 0;

// =====================================================
// 7. SERIAL PROTECTION
// =====================================================

void safePrint(const String& message) {

    if (serialMutex != NULL) {

        if (xSemaphoreTake(
                serialMutex,
                pdMS_TO_TICKS(1000)
            ) == pdTRUE) {

            Serial.println(message);

            xSemaphoreGive(serialMutex);
        }
    }
}

// =====================================================
// 8. MQTT PUBLISH FUNCTIONS
// =====================================================

bool publishSensors(const EventData& data) {

    if (!mqttClient.connected()) {
        return false;
    }

    mqttClient.beginMessage(
        TOPIC_SENSORS,
        false,
        0
    );

    mqttClient.print("{");

    mqttClient.print("\"ts\":");
    mqttClient.print(data.timestampMs);

    mqttClient.print(",\"mic\":");
    mqttClient.print(data.mic);

    mqttClient.print(",\"light\":");
    mqttClient.print(data.light);

    mqttClient.print(",\"accelX\":");
    mqttClient.print(data.accelX, 3);

    mqttClient.print(",\"micNorm\":");
    mqttClient.print(data.micNorm, 3);

    mqttClient.print(",\"lightNorm\":");
    mqttClient.print(data.lightNorm, 3);

    mqttClient.print(",\"level\":");
    mqttClient.print(data.level, 3);

    mqttClient.print(",\"speech\":");
    mqttClient.print(data.speech ? "true" : "false");

    mqttClient.print("}");

    return mqttClient.endMessage();
}

// -----------------------------------------------------

bool publishAlert(const EventData& data) {

    if (!mqttClient.connected()) {
        return false;
    }

    mqttClient.beginMessage(
        TOPIC_ALERT,
        false,
        1
    );

    mqttClient.print("{");

    mqttClient.print("\"dev\":\"");
    mqttClient.print(MQTT_CLIENT_ID);
    mqttClient.print("\"");

    mqttClient.print(",\"ts\":");
    mqttClient.print(data.timestampMs);

    mqttClient.print(",\"speech\":true");

    mqttClient.print(",\"level\":");
    mqttClient.print(data.level, 3);

    mqttClient.print("}");

    return mqttClient.endMessage();
}

// -----------------------------------------------------

bool publishInference(const InferenceResult& result) {

    if (!mqttClient.connected()) {
        return false;
    }

    mqttClient.beginMessage(
        TOPIC_EDGE_WORD,
        false,
        1
    );

    mqttClient.print("{");

    mqttClient.print("\"ts\":");
    mqttClient.print(result.timestampMs);

    mqttClient.print(",\"idx\":");
    mqttClient.print(result.idx);

    mqttClient.print(",\"cls\":");
    mqttClient.print(result.cls);

    mqttClient.print(",\"us\":");
    mqttClient.print(result.inferenceTimeUs);

    mqttClient.print("}");

    return mqttClient.endMessage();
}

// =====================================================
// 9. NON-BLOCKING WIFI CONNECTION
// =====================================================

void startWiFiConnection() {

    if (WiFi.status() == WL_CONNECTED) {

        wifiConnecting = false;
        return;
    }

    if (wifiConnecting) {
        return;
    }

    safePrint("Starting WiFi connection...");

    WiFi.mode(WIFI_STA);

    WiFi.begin(
        WIFI_SSID,
        WIFI_PASSWORD
    );

    wifiConnecting = true;
    wifiConnectStart = millis();
}

// =====================================================
// 10. MQTT CONNECTION
// =====================================================

bool connectMQTT() {

    if (mqttClient.connected()) {
        return true;
    }

    if (WiFi.status() != WL_CONNECTED) {
        return false;
    }

    mqttClient.setId(MQTT_CLIENT_ID);

    safePrint("Connecting to MQTT...");

    if (mqttClient.connect(
            MQTT_BROKER,
            MQTT_PORT
        )) {

        safePrint("MQTT CONNECTED!");

        return true;

    } else {

        safePrint("MQTT connection failed.");

        return false;
    }
}

// =====================================================
// 11. TASK 1: ACQUISITION
// =====================================================

void taskAcquisition(void* parameter) {

    Sample sample;

    TickType_t lastWakeTime =
        xTaskGetTickCount();

    uint32_t lastDiag = 0;

    while (true) {

        if (millis() - lastDiag >= 10000) {

            lastDiag = millis();

            safePrint(
                "[CHRONO] AcquisitionTask t=" +
                String(millis()) +
                " ms | stack libre=" +
                String(
                    uxTaskGetStackHighWaterMark(NULL)
                )
            );
        }

        // Read microphone
        sample.mic = constrain(
            analogRead(MIC_PIN),
            0,
            4095
        );

        // Read light sensor
        sample.light = constrain(
            analogRead(LIGHT_PIN),
            0,
            4095
        );

        // Read MPU6050
        if (mpuReady) {

            sensors_event_t accel;
            sensors_event_t gyro;
            sensors_event_t temperature;

            mpu.getEvent(
                &accel,
                &gyro,
                &temperature
            );

            sample.accelX =
                accel.acceleration.x;

            if (!isfinite(sample.accelX) ||
                fabsf(sample.accelX) > 156.96f) {

                sample.accelX = 0.0f;

                safePrint(
                    "WARNING: MPU6050 invalid value ignored."
                );
            }

        } else {

            sample.accelX = 0.0f;
        }

        sample.timestampMs = millis();

        // Send sample to qRaw
        if (xQueueSend(
                qRaw,
                &sample,
                pdMS_TO_TICKS(50)
            ) == pdTRUE) {

            rawSent++;

        } else {

            safePrint("ERROR: qRaw full.");
        }

        vTaskDelayUntil(
            &lastWakeTime,
            pdMS_TO_TICKS(
                ACQUISITION_PERIOD_MS
            )
        );
    }
}

// =====================================================
// 12. TASK 2: DETECTION
// =====================================================

void taskDetection(void* parameter) {

    Sample sample;
    EventData event;

    float micBuffer[MOVING_AVG_SIZE] = {0};

    int bufferIndex = 0;
    int bufferCount = 0;

    bool previousSpeech = false;

    uint32_t lastDiag = 0;

    while (true) {

        if (millis() - lastDiag >= 10000) {

            lastDiag = millis();

            safePrint(
                "[CHRONO] DetectionTask t=" +
                String(millis()) +
                " ms | stack libre=" +
                String(
                    uxTaskGetStackHighWaterMark(NULL)
                )
            );
        }

        if (xQueueReceive(
                qRaw,
                &sample,
                portMAX_DELAY
            ) == pdTRUE) {

            rawReceived++;

            event.mic = sample.mic;
            event.light = sample.light;
            event.accelX = sample.accelX;

            event.timestampMs =
                sample.timestampMs;

            event.micNorm =
                sample.mic / 4095.0f;

            event.lightNorm =
                sample.light / 4095.0f;

            // Moving average
            micBuffer[bufferIndex] =
                event.micNorm;

            bufferIndex =
                (bufferIndex + 1) %
                MOVING_AVG_SIZE;

            if (bufferCount < MOVING_AVG_SIZE) {
                bufferCount++;
            }

            float sum = 0.0f;

            for (int i = 0; i < bufferCount; i++) {
                sum += micBuffer[i];
            }

            event.level =
                sum / bufferCount;

            bool speechBeforeUpdate =
                previousSpeech;

            // Speech detection
            if (!previousSpeech &&
                event.level >= SEUIL_HAUT) {

                previousSpeech = true;

                digitalWrite(
                    LED_LOCAL_PIN,
                    HIGH
                );

                safePrint("LOCAL ALERT: LED ON");
            }

            else if (previousSpeech &&
                     event.level <= SEUIL_BAS) {

                previousSpeech = false;

                digitalWrite(
                    LED_LOCAL_PIN,
                    LOW
                );

                safePrint("LOCAL ALERT: LED OFF");
            }

            event.speech = previousSpeech;

            // New alert transition
            event.alertChanged =
                (!speechBeforeUpdate &&
                 previousSpeech);

            // Send event without blocking DetectionTask
            if (xQueueSend(
                    qEvt,
                    &event,
                    0
                ) == pdTRUE) {

                eventSent++;

            } else {

                safePrint("ERROR: qEvt full.");
            }
        }
    }
}

// =====================================================
// 13. TASK 3: EDGE INFERENCE
// =====================================================

void taskInference(void* parameter) {

    safePrint("================================");
    safePrint("EDGE INFERENCE TASK STARTED");

    safePrint(
        "Number of tests: " +
        String(N_TEST)
    );

    safePrint(
        "Number of features: " +
        String(N_FEAT)
    );

    safePrint("Reference: Python predictions");
    safePrint("================================");

    int correct = 0;

    uint64_t totalTimeUs = 0;

    uint32_t maxTimeUs = 0;

    for (int i = 0; i < N_TEST; i++) {

        float features[N_FEAT];

        for (int j = 0; j < N_FEAT; j++) {

            features[j] = TEST_X[i][j];
        }

        uint32_t startTime = micros();

        int prediction =
            (int)edgeModel.predict(features);

        uint32_t elapsedTime =
            micros() - startTime;

        int expected =
            TEST_PY_PRED[i];

        bool isCorrect =
            (prediction == expected);

        if (isCorrect) {
            correct++;
        }

        totalTimeUs += elapsedTime;

        if (elapsedTime > maxTimeUs) {
            maxTimeUs = elapsedTime;
        }

        InferenceResult result;

        result.idx = i;
        result.cls = prediction;
        result.expected = expected;

        result.inferenceTimeUs =
            elapsedTime;

        result.timestampMs = millis();

        safePrint(
            "Sample " + String(i) +
            " | PythonRef: " + String(expected) +
            " | ESP32: " + String(prediction) +
            " | Time: " + String(elapsedTime) +
            " us | " +
            (isCorrect ? "OK" : "ERROR")
        );

        // Wait for space because all results must be kept
        if (xQueueSend(
                qInference,
                &result,
                portMAX_DELAY
            ) == pdTRUE) {

            inferenceSent++;
        }
    }

    float accuracy =
        (100.0f * correct) / N_TEST;

    float averageTime =
        (float)totalTimeUs / N_TEST;

    safePrint("================================");
    safePrint("EDGE INFERENCE FINISHED");

    safePrint(
        "Correct predictions: " +
        String(correct) +
        "/" +
        String(N_TEST)
    );

    safePrint(
        "Accuracy: " +
        String(accuracy, 2) +
        "%"
    );

    safePrint(
        "Total inference time: " +
        String((unsigned long)totalTimeUs) +
        " us"
    );

    safePrint(
        "Average inference time: " +
        String(averageTime, 2) +
        " us"
    );

    safePrint(
        "Maximum inference time: " +
        String(maxTimeUs) +
        " us"
    );

    safePrint(
        "InferenceTask stack libre (words): " +
        String(
            uxTaskGetStackHighWaterMark(NULL)
        )
    );

    safePrint("================================");

    vTaskDelete(NULL);
}

// =====================================================
// 14. TASK 4: COMMUNICATION
// =====================================================

void taskCommunication(void* parameter) {

    EventData event;
    EventData latestData = {};

    InferenceResult inference;

    bool hasSensorData = false;

    uint32_t lastSensorPublish = 0;
    uint32_t lastWiFiAttempt = 0;
    uint32_t lastMQTTAttempt = 0;
    uint32_t lastStatsPrint = 0;

    while (true) {

        // =============================================
        // WIFI CONNECTION STATUS
        // =============================================

        if (WiFi.status() == WL_CONNECTED) {

            if (wifiConnecting) {

                wifiConnecting = false;

                safePrint("WIFI CONNECTED!");

                safePrint(
                    "IP: " +
                    WiFi.localIP().toString()
                );
            }

        } else {

            if (wifiConnecting &&
                millis() - wifiConnectStart >=
                WIFI_CONNECT_TIMEOUT_MS) {

                wifiConnecting = false;

                safePrint(
                    "WiFi connection timeout."
                );
            }
        }

        // =============================================
        // NORMAL WIFI RECONNECTION
        // =============================================

        if (WiFi.status() != WL_CONNECTED &&
            !wifiConnecting) {

            if (millis() - lastWiFiAttempt >=
                WIFI_RETRY_INTERVAL_MS) {

                lastWiFiAttempt = millis();

                startWiFiConnection();
            }
        }

        // =============================================
        // MQTT RECONNECTION
        // =============================================

        if (WiFi.status() == WL_CONNECTED &&
            !mqttClient.connected()) {

            if (millis() - lastMQTTAttempt >= 3000) {

                lastMQTTAttempt = millis();

                connectMQTT();
            }
        }

        // =============================================
        // RECEIVE EVENTS
        // =============================================

        // Always empty qEvt, even when WiFi is OFF
        while (xQueueReceive(
                   qEvt,
                   &event,
                   0
               ) == pdTRUE) {

            eventReceived++;

            latestData = event;

            hasSensorData = true;

            // Save new alerts for later MQTT delivery
            if (event.alertChanged && event.speech) {

                if (xQueueSend(
                        qAlerts,
                        &event,
                        0
                    ) == pdTRUE) {

                    alertsQueued++;

                    safePrint(
                        "ALERT added to queue."
                    );

                } else {

                    safePrint(
                        "WARNING: qAlerts full."
                    );
                }
            }
        }

        // =============================================
        // MQTT COMMUNICATION
        // =============================================

        if (mqttClient.connected()) {

            mqttClient.poll();

            // -----------------------------------------
            // SEND PENDING ALERTS
            // -----------------------------------------

            for (int a = 0; a < 3; a++) {

                EventData queuedAlert;

                if (xQueuePeek(
                        qAlerts,
                        &queuedAlert,
                        0
                    ) != pdTRUE) {

                    break;
                }

                if (publishAlert(queuedAlert)) {

                    xQueueReceive(
                        qAlerts,
                        &queuedAlert,
                        0
                    );

                    alertsPublished++;

                    safePrint(
                        "ALERT MQTT SENT - QoS 1"
                    );

                } else {

                    safePrint(
                        "WARNING: Alert publish failed."
                    );

                    break;
                }
            }

            // -----------------------------------------
            // SEND SENSOR DATA
            // -----------------------------------------

            if (hasSensorData &&
                millis() - lastSensorPublish >=
                SENSOR_PERIOD_MS) {

                if (publishSensors(latestData)) {

                    lastSensorPublish = millis();

                    safePrint("Sensors published.");
                }
            }

            // -----------------------------------------
            // SEND INFERENCE RESULTS
            // -----------------------------------------

            for (int k = 0; k < 5; k++) {

                if (xQueueReceive(
                        qInference,
                        &inference,
                        0
                    ) != pdTRUE) {

                    break;
                }

                if (publishInference(inference)) {

                    inferencePublished++;

                    safePrint(
                        "EDGE WORD: index=" +
                        String(inference.idx) +
                        " class=" +
                        String(inference.cls) +
                        " time=" +
                        String(inference.inferenceTimeUs) +
                        " us"
                    );

                } else {

                    // Return the result to the front
                    xQueueSendToFront(
                        qInference,
                        &inference,
                        0
                    );

                    break;
                }

                mqttClient.poll();
            }
        }

        // =============================================
        // FREERTOS STATUS
        // =============================================

        if (millis() - lastStatsPrint >= 5000) {

            lastStatsPrint = millis();

            safePrint(
                "========== FREERTOS STATUS =========="
            );

            safePrint(
                "[CHRONO] CommunicationTask t=" +
                String(millis()) +
                " ms | stack libre=" +
                String(
                    uxTaskGetStackHighWaterMark(NULL)
                )
            );

            safePrint(
                "WiFi: " +
                String(
                    WiFi.status() == WL_CONNECTED
                    ? "CONNECTED"
                    : "DISCONNECTED"
                )
            );

            safePrint(
                "MQTT: " +
                String(
                    mqttClient.connected()
                    ? "CONNECTED"
                    : "DISCONNECTED"
                )
            );

            safePrint(
                "Raw sent: " +
                String(rawSent) +
                " | Raw received: " +
                String(rawReceived)
            );

            safePrint(
                "Events sent: " +
                String(eventSent) +
                " | Events received: " +
                String(eventReceived)
            );

            safePrint(
                "Inference queued: " +
                String(inferenceSent) +
                " | Published: " +
                String(inferencePublished)
            );

            safePrint(
                "qRaw waiting: " +
                String(
                    uxQueueMessagesWaiting(qRaw)
                )
            );

            safePrint(
                "qEvt waiting: " +
                String(
                    uxQueueMessagesWaiting(qEvt)
                )
            );

            safePrint(
                "qInference waiting: " +
                String(
                    uxQueueMessagesWaiting(qInference)
                )
            );

            safePrint(
                "qAlerts waiting: " +
                String(
                    uxQueueMessagesWaiting(qAlerts)
                ) +
                " | queued=" +
                String(alertsQueued) +
                " | published=" +
                String(alertsPublished)
            );

            safePrint(
                "====================================="
            );
        }

        vTaskDelay(pdMS_TO_TICKS(10));
    }
}

// =====================================================
// 15. SETUP
// =====================================================

void setup() {

    Serial.begin(115200);

    delay(1000);

    Serial.println();

    Serial.println("================================");
    Serial.println("SIGNBRIDGE - ESP32 EDGE FIRMWARE");
    Serial.println("FINAL EDGE FIRMWARE");
    Serial.println("RANDOM FOREST - 24 CLASSES");
    Serial.println("WIFI MQTT - FREERTOS");
    Serial.println("================================");

    // WiFi mode
    WiFi.mode(WIFI_STA);

    // ADC configuration
    analogReadResolution(12);

    pinMode(MIC_PIN, INPUT);
    pinMode(LIGHT_PIN, INPUT);

    // Local LED
    pinMode(LED_LOCAL_PIN, OUTPUT);

    digitalWrite(
        LED_LOCAL_PIN,
        LOW
    );

    // MPU6050
    Wire.begin(21, 22);

    mpuReady = mpu.begin();

    if (mpuReady) {

        Serial.println(
            "MPU6050 initialized."
        );

        mpu.setAccelerometerRange(
            MPU6050_RANGE_8_G
        );

        mpu.setGyroRange(
            MPU6050_RANGE_500_DEG
        );

        mpu.setFilterBandwidth(
            MPU6050_BAND_21_HZ
        );

    } else {

        Serial.println(
            "WARNING: MPU6050 not found."
        );
    }

    // =============================================
    // CREATE QUEUES
    // =============================================

    qRaw = xQueueCreate(
        10,
        sizeof(Sample)
    );

    qEvt = xQueueCreate(
        50,
        sizeof(EventData)
    );

    qInference = xQueueCreate(
        N_TEST,
        sizeof(InferenceResult)
    );

    qAlerts = xQueueCreate(
        10,
        sizeof(EventData)
    );

    serialMutex = xSemaphoreCreateMutex();

    if (qRaw == NULL ||
        qEvt == NULL ||
        qInference == NULL ||
        qAlerts == NULL ||
        serialMutex == NULL) {

        Serial.println(
            "ERROR: FreeRTOS resource creation failed."
        );

        while (true) {
            delay(1000);
        }
    }

    Serial.println(
        "FreeRTOS queues created."
    );

    Serial.println(
        "Serial mutex created."
    );

    // =============================================
    // TASK 1: ACQUISITION
    // =============================================

    xTaskCreatePinnedToCore(
        taskAcquisition,
        "AcquisitionTask",
        4096,
        NULL,
        3,
        NULL,
        1
    );

    // =============================================
    // TASK 2: DETECTION
    // =============================================

    xTaskCreatePinnedToCore(
        taskDetection,
        "DetectionTask",
        4096,
        NULL,
        2,
        NULL,
        1
    );

    // =============================================
    // TASK 4: COMMUNICATION
    // =============================================

    xTaskCreatePinnedToCore(
        taskCommunication,
        "CommunicationTask",
        6144,
        NULL,
        1,
        NULL,
        1
    );

    // =============================================
    // TASK 3: INFERENCE
    // =============================================

    xTaskCreatePinnedToCore(
        taskInference,
        "InferenceTask",
        8192,
        NULL,
        2,
        NULL,
        1
    );

    Serial.println(
        "All FreeRTOS tasks created."
    );
}

// =====================================================
// 16. LOOP
// =====================================================

void loop() {

    vTaskDelay(
        pdMS_TO_TICKS(1000)
    );
}
