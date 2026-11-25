
# Tableau des tâches FreeRTOS – SignBridge

| Tâche | Période | Priorité | Rôle |
|---|---|---|---|
| Acquisition | 100 ms | 3 | Lire les données des trois capteurs : microphone, luminosité et accéléromètre |
| Détection | À chaque nouvel échantillon (100 ms nominal) | 2 | Normaliser les mesures, calculer la moyenne mobile sur 5 échantillons et détecter la parole |
| Communication | Publication chaque 1 seconde et alerte événementielle | 1 | Envoyer les mesures et les alertes vers le broker MQTT |

## Timer logiciel

Un timer FreeRTOS périodique de 1 seconde déclenche la publication des mesures sur MQTT.

## Justification des priorités

- Acquisition (priorité 3) : priorité élevée pour ne pas manquer les échantillons des capteurs.
- Détection (priorité 2) : traiter rapidement les nouvelles mesures.
- Communication (priorité 1) : priorité plus faible car le réseau tolère un léger retard.
