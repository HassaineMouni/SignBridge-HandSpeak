# Jalon 3 — Edge ESP32 & Bracelet Simulé

**Responsable :** LALLAOUI Ouarda (Équipe HandSpeak — n° 26)

## Liens Wokwi publics
- **ESP32 Edge :** https://wokwi.com/projects/483849589680137217
- **ESP32 Bracelet :** https://wokwi.com/projects/483856925881245697

## Contenu du dossier
- `edge_simulation.png` : Circuit Wokwi Edge (ESP32 + capteurs) et moniteur série
- `edge_inference.png` : Tâche d'inférence Edge (`Sample 0` à `18`)
- `edge_queue_stats.png` : Résultat final (100/100), `ALERT QoS 1` et `FREERTOS STATUS`
- `edge_word_serial.png` : Publications `EDGE WORD` sur le moniteur série
- `bracelet_simulation.png` : Circuit Wokwi Bracelet (LED + buzzer)
- `bracelet_serial.png` : Réception de `bracelet/cmd` et activation
- `mqtt_word_sensors_alert.png` : Messages broker (`edge/word`, `edge/sensors`, `edge/alert`)
- `flash_ram.png` : Utilisation Flash (86 %) et RAM (17 %)
