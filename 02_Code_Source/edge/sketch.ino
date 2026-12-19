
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

#include "model_edge.h"
#include "test_data.h"

// =====================================================
// 1. CONFIGURATION
// =====================================================

const char* WIFI_SSID = "Wokwi-GUEST";
const char* WIFI_PASSWORD = "";

const char* MQTT_BROKER = "broker.hivemq.com";
const int MQTT_PORT = 1883;

const char* MQTT_CLIENT_ID = "esp32-box-warda-test";

// MQTT Topics
const char* TOPIC_SENSORS =
    "m2i2a/equipe26/edge/sensors";

const char* TOPIC_ALERT =
    "m2i2a/equipe26/edge/alert";

const char* TOPIC_BRACELET_CMD =
    "m2i2a/equipe26/bracelet/cmd";

const char* TOPIC_EDGE_WORD =
    "m2i2a/equipe26/edge/word";

// ESP32 Pins
#define MIC_PIN 34
#define LIGHT_PIN 35

// Detection
#define SPEECH_THRESHOLD 0.50f
#define MOVING_AVG_SIZE 5

// Periods
#define ACQUISITION_PERIOD_MS 100
#define SENSOR_PERIOD_MS 1000

// =====================================================
// 2. OBJECTS
// =====================================================

WiFiClient wifiClient;
MqttClient mqttClient(wifiClient);

Adafruit_MPU6050 mpu;

bool mpuReady = false;

Eloquent::ML::Port::RandomForest edgeModel;

// =====================================================
// 3. STRUCTURES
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
// 4. FREERTOS QUEUES AND MUTEX
// =====================================================

QueueHandle_t qRaw;
QueueHandle_t qEvt;
QueueHandle_t qInference;

SemaphoreHandle_t serialMutex;

/*
   qRaw:
   AcquisitionTask -> DetectionTask

   qEvt:
   DetectionTask -> CommunicationTask

   qInference:
   InferenceTask -> CommunicationTask

   serialMutex:
   Protects Serial output between tasks.
*/

// =====================================================
// 5. COUNTERS
// =====================================================

volatile uint32_t rawSent = 0;
volatile uint32_t rawReceived = 0;

volatile uint32_t eventSent = 0;
volatile uint32_t eventReceived = 0;

volatile uint32_t inferenceSent = 0;
volatile uint32_t inferencePublished = 0;

// =====================================================
// 6. SERIAL PROTECTION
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
// 7. MQTT PUBLISH FUNCTIONS
// =====================================================

// Sensor data - QoS 0
bool publishSensors(const EventData& data) {

    if (!mqttClient.connected()) {
        return false;
    }

    mqttClient.beginMessage(TOPIC_SENSORS, false, 0);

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

    bool result = mqttClient.endMessage();

    return result;
}

// Alert - QoS 1
bool publishAlert(const EventData& data) {

    if (!mqttClient.connected()) {
        return false;
    }

    mqttClient.beginMessage(TOPIC_ALERT, false, 1);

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

// Bracelet command - QoS 1
bool publishBraceletCommand() {

    if (!mqttClient.connected()) {
        return false;
    }

    mqttClient.beginMessage(
        TOPIC_BRACELET_CMD,
        false,
        1
    );

    mqttClient.print("{\"pattern\":\"short\"}");

    return mqttClient.endMessage();
}

// Edge inference result - QoS 1
bool publishInference(const InferenceResult& result) {

    if (!mqttClient.connected()) {
        return false;
    }

    mqttClient.beginMessage(TOPIC_EDGE_WORD, false, 1);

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
// 8. WIFI CONNECTION
// =====================================================

void connectWiFi() {

    if (WiFi.status() == WL_CONNECTED) {
        return;
    }

    safePrint("Connecting to WiFi...");

    WiFi.mode(WIFI_STA);

    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

    uint32_t start = millis();

    while (WiFi.status() != WL_CONNECTED &&
           millis() - start < 15000) {

        vTaskDelay(pdMS_TO_TICKS(500));
    }

    if (WiFi.status() == WL_CONNECTED) {

        safePrint("WiFi connected.");

        safePrint(
            "IP: " + WiFi.localIP().toString()
        );

    } else {

        safePrint("WiFi connection failed.");
    }
}

// =====================================================
// 9. MQTT CONNECTION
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

    if (mqttClient.connect(MQTT_BROKER, MQTT_PORT)) {

        safePrint("MQTT connected.");

        return true;
    }

    safePrint("MQTT connection failed.");

    return false;
}

// =====================================================
// 10. TASK 1: ACQUISITION
// =====================================================

void taskAcquisition(void* parameter) {

    Sample sample;

    TickType_t lastWakeTime = xTaskGetTickCount();

    while (true) {

        sample.mic = analogRead(MIC_PIN);

        sample.light = analogRead(LIGHT_PIN);

        if (mpuReady) {

            sensors_event_t accel;
            sensors_event_t gyro;
            sensors_event_t temperature;

            mpu.getEvent(
                &accel,
                &gyro,
                &temperature
            );

            sample.accelX = accel.acceleration.x;

        } else {

            sample.accelX = 0.0f;
        }

        sample.timestampMs = millis();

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
            pdMS_TO_TICKS(ACQUISITION_PERIOD_MS)
        );
    }
}

// =====================================================
// 11. TASK 2: DETECTION
// =====================================================

void taskDetection(void* parameter) {

    Sample sample;
    EventData event;

    float micBuffer[MOVING_AVG_SIZE] = {0};

    int bufferIndex = 0;
    int bufferCount = 0;

    bool previousSpeech = false;

    while (true) {

        if (xQueueReceive(
                qRaw,
                &sample,
                portMAX_DELAY
            ) == pdTRUE) {

            rawReceived++;

            event.mic = sample.mic;
            event.light = sample.light;

            event.accelX = sample.accelX;

            event.timestampMs = sample.timestampMs;

            event.micNorm =
                sample.mic / 4095.0f;

            event.lightNorm =
                sample.light / 4095.0f;

            // Moving average
            micBuffer[bufferIndex] = event.micNorm;

            bufferIndex =
                (bufferIndex + 1) % MOVING_AVG_SIZE;

            if (bufferCount < MOVING_AVG_SIZE) {
                bufferCount++;
            }

            float sum = 0.0f;

            for (int i = 0; i < bufferCount; i++) {
                sum += micBuffer[i];
            }

            event.level = sum / bufferCount;

            // Threshold detection
            event.speech =
                (event.level > SPEECH_THRESHOLD);

            // Rising edge detection
            event.alertChanged =
                (!previousSpeech && event.speech);

            previousSpeech = event.speech;

            if (xQueueSend(
                    qEvt,
                    &event,
                    pdMS_TO_TICKS(50)
                ) == pdTRUE) {

                eventSent++;

            } else {

                safePrint("ERROR: qEvt full.");
            }
        }
    }
}

// =====================================================
// 12. TASK 3: EDGE INFERENCE
// =====================================================

void taskInference(void* parameter) {

    safePrint("================================");
    safePrint("EDGE INFERENCE TASK STARTED");

    safePrint(
        "Number of tests: " + String(N_TEST)
    );

    safePrint(
        "Number of features: " + String(N_FEAT)
    );

    safePrint("================================");

    int correct = 0;

    uint64_t totalTimeUs = 0;

    uint32_t maxTimeUs = 0;

    for (int i = 0; i < N_TEST; i++) {

        float features[N_FEAT];

        // Prepare feature vector
        for (int j = 0; j < N_FEAT; j++) {

            features[j] = TEST_X[i][j];
        }

        // Measure inference time
        uint32_t startTime = micros();

        int prediction =
            (int)edgeModel.predict(features);

        uint32_t elapsedTime =
            (uint32_t)(micros() - startTime);

        // Ground truth
        int expected = TEST_Y[i];

        bool isCorrect =
            (prediction == expected);

        if (isCorrect) {
            correct++;
        }

        totalTimeUs += elapsedTime;

        if (elapsedTime > maxTimeUs) {
            maxTimeUs = elapsedTime;
        }

        // Prepare MQTT result
        InferenceResult result;

        result.idx = i;
        result.cls = prediction;
        result.expected = expected;

        result.inferenceTimeUs = elapsedTime;
        result.timestampMs = millis();

        // Serial result
        String line =
            "Sample " + String(i) +
            " | Expected: " + String(expected) +
            " | Predicted: " + String(prediction) +
            " | Time: " + String(elapsedTime) +
            " us | " +
            (isCorrect ? "OK" : "ERROR");

        safePrint(line);

        // Send result to CommunicationTask
        if (xQueueSend(
                qInference,
                &result,
                portMAX_DELAY
            ) == pdTRUE) {

            inferenceSent++;
        }
    }

    // Final statistics
    float accuracy =
        (100.0f * correct) / N_TEST;

    float averageTime =
        (float)totalTimeUs / N_TEST;

    safePrint("================================");
    safePrint("EDGE INFERENCE FINISHED");

    safePrint(
        "Correct predictions: " +
        String(correct) + "/" + String(N_TEST)
    );

    safePrint(
        "Accuracy: " +
        String(accuracy, 2) + "%"
    );

    safePrint(
        "Total inference time: " +
        String((unsigned long)totalTimeUs) + " us"
    );

    safePrint(
        "Average inference time: " +
        String(averageTime, 2) + " us"
    );

    safePrint(
        "Maximum inference time: " +
        String(maxTimeUs) + " us"
    );

    safePrint("================================");

    vTaskDelete(NULL);
}

// =====================================================
// 13. TASK 4: COMMUNICATION
// =====================================================

void taskCommunication(void* parameter) {

    EventData event;
    EventData latestData = {};
    EventData alertData;

    InferenceResult inference;

    bool hasSensorData = false;

    bool pendingAlert = false;
    bool pendingBraceletCommand = false;

    uint32_t lastSensorPublish = 0;
    uint32_t lastWiFiAttempt = 0;
    uint32_t lastMQTTAttempt = 0;
    uint32_t lastStatsPrint = 0;

    while (true) {

        // WiFi reconnection
        if (WiFi.status() != WL_CONNECTED) {

            if (millis() - lastWiFiAttempt >= 5000) {

                lastWiFiAttempt = millis();

                connectWiFi();
            }
        }

        // MQTT reconnection
        if (WiFi.status() == WL_CONNECTED &&
            !mqttClient.connected()) {

            if (millis() - lastMQTTAttempt >= 3000) {

                lastMQTTAttempt = millis();

                connectMQTT();
            }
        }

        // Receive sensor events
        while (xQueueReceive(
                   qEvt,
                   &event,
                   0
               ) == pdTRUE) {

            eventReceived++;

            latestData = event;

            hasSensorData = true;

            if (event.alertChanged && event.speech) {

                pendingAlert = true;

                alertData = event;

                pendingBraceletCommand = true;

                safePrint("ALERTE: PAROLE DETECTEE!");
            }
        }

        // MQTT communication
        if (mqttClient.connected()) {

            mqttClient.poll();

            // Alert QoS 1
            if (pendingAlert) {

                if (publishAlert(alertData)) {

                    pendingAlert = false;

                    safePrint("ALERT MQTT SENT - QoS 1");
                }
            }

            // Bracelet command QoS 1
            if (pendingBraceletCommand) {

                if (publishBraceletCommand()) {

                    pendingBraceletCommand = false;

                    safePrint(
                        "BRACELET COMMAND SENT - QoS 1"
                    );
                }
            }

            // Periodic sensor publication
            if (hasSensorData &&
                millis() - lastSensorPublish >=
                SENSOR_PERIOD_MS) {

                if (publishSensors(latestData)) {

                    lastSensorPublish = millis();

                    safePrint("Sensors published.");
                }
            }

            // Drain up to 5 inference results per cycle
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

                    xQueueSendToFront(
                        qInference,
                        &inference,
                        portMAX_DELAY
                    );

                    break;
                }

                mqttClient.poll();
            }
        }

        // FreeRTOS statistics
        if (millis() - lastStatsPrint >= 5000) {

            lastStatsPrint = millis();

            safePrint("========== FREERTOS STATUS ==========");

            safePrint(
                "Raw sent: " + String(rawSent) +
                " | Raw received: " + String(rawReceived)
            );

            safePrint(
                "Events sent: " + String(eventSent) +
                " | Events received: " + String(eventReceived)
            );

            safePrint(
                "Inference queued: " + String(inferenceSent) +
                " | Published: " + String(inferencePublished)
            );

            safePrint(
                "qRaw waiting: " +
                String(uxQueueMessagesWaiting(qRaw))
            );

            safePrint(
                "qEvt waiting: " +
                String(uxQueueMessagesWaiting(qEvt))
            );

            safePrint(
                "qInference waiting: " +
                String(uxQueueMessagesWaiting(qInference))
            );

            safePrint("=====================================");
        }

        vTaskDelay(pdMS_TO_TICKS(10));
    }
}

// =====================================================
// 14. SETUP
// =====================================================

void setup() {

    Serial.begin(115200);

    delay(1000);

    Serial.println();
    Serial.println("================================");
    Serial.println("SIGNBRIDGE - ESP32 EDGE FIRMWARE");
    Serial.println("JALON 3");
    Serial.println("================================");

    // ADC
    analogReadResolution(12);

    pinMode(MIC_PIN, INPUT);
    pinMode(LIGHT_PIN, INPUT);

    // MPU6050
    Wire.begin(21, 22);

    mpuReady = mpu.begin();

    if (mpuReady) {

        Serial.println("MPU6050 initialized.");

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

    // Create queues
    qRaw = xQueueCreate(
        10,
        sizeof(Sample)
    );

    qEvt = xQueueCreate(
        50,
        sizeof(EventData)
    );

    // One slot for every test result
    qInference = xQueueCreate(
        N_TEST,
        sizeof(InferenceResult)
    );

    // Create mutex
    serialMutex = xSemaphoreCreateMutex();

    if (qRaw == NULL ||
        qEvt == NULL ||
        qInference == NULL ||
        serialMutex == NULL) {

        Serial.println(
            "ERROR: FreeRTOS resource creation failed."
        );

        while (true) {
            delay(1000);
        }
    }

    Serial.println("FreeRTOS queues created.");
    Serial.println("Serial mutex created.");

    // Acquisition task
    xTaskCreatePinnedToCore(
        taskAcquisition,
        "AcquisitionTask",
        4096,
        NULL,
        3,
        NULL,
        1
    );

    // Detection task
    xTaskCreatePinnedToCore(
        taskDetection,
        "DetectionTask",
        4096,
        NULL,
        2,
        NULL,
        1
    );

    // Communication task
    xTaskCreatePinnedToCore(
        taskCommunication,
        "CommunicationTask",
        6144,
        NULL,
        1,
        NULL,
        1
    );

    // Edge inference task
    xTaskCreatePinnedToCore(
        taskInference,
        "InferenceTask",
        8192,
        NULL,
        2,
        NULL,
        1
    );

    Serial.println("All FreeRTOS tasks created.");
}

// =====================================================
// 15. LOOP
// =====================================================

void loop() {

    vTaskDelay(pdMS_TO_TICKS(1000));
}
