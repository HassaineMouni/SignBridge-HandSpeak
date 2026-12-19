# edge

Firmware de l'ESP32 (Edge) et du bracelet simulé sous Wokwi — SignBridge (Équipe HandSpeak, n° 26).  
## Liens Wokwi publics
- **ESP32 Edge :** https://wokwi.com/projects/483849589680137217
- **ESP32 Bracelet :** https://wokwi.com/projects/483856925881245697

## Fichiers
- `sketch.ino` : Firmware ESP32 Edge (capteurs, FreeRTOS avec queues/mutex, MQTT QoS 1 avec `ts`, tâche d'inférence)
- `diagram.json` : Schéma du circuit Wokwi Edge (ESP32 + potentiomètre + LDR + MPU6050)
- `bracelet.ino` : Firmware ESP32 du bracelet simulé (LED + buzzer sur `m2i2a/equipe26/bracelet/cmd`)
- `bracelet_diagram.json` : Schéma du circuit Wokwi du bracelet
- `model_edge.h` : Modèle Edge généré (`micromlgen`)
- `test_data.h` : 100 vecteurs de test (82 caractéristiques)
- `predict_edge_python.py` : Émulation Python du modèle Edge pour le contrôle de cohérence PC / simulateur
- `edge_python_preds.txt` : Prédictions de référence générées par Python sur `test_data.h`

## Topics MQTT utilisés
- `m2i2a/equipe26/edge/sensors` (QoS 0, avec `ts`)
- `m2i2a/equipe26/edge/alert` (QoS 1, avec `ts`)
- `m2i2a/equipe26/edge/word` (QoS 1, avec `ts`, `idx`, `cls`, `us`)
