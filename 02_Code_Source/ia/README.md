# SignBridge — Traduction de la Langue des Signes en Temps Réel

SignBridge est un système d'intelligence artificielle dédié à la reconnaissance et à la traduction en temps réel de la langue des signes (ASL) à partir de flux vidéo. Conçu autour d'une architecture hybride **Edge (ESP32)** et **Fog (PC)**, il repose sur l'extraction de repères anatomiques par vision par ordinateur couplée à des modèles optimisés, ainsi qu'à un module de vision dédié pour l'alphabet complet A–Z.

## Objectifs et Fonctionnalités

- **Reconnaissance en temps réel** : Détection fluide des gestes de la main via webcam ou flux vidéo standard.
- **Architecture duale Edge / Fog** (alignée sur les **24 classes** de la démonstration : `0 1 3 4 5 7 8 9` et `b c d f g h i k l p r u v w x y`, hors `z`, `2`, `6`) :
  - **Edge (ESP32 / Wokwi)** : Modèle Random Forest ultra-compact (`model_edge_24.h`, **64,8 Ko**) exporté via `micromlgen` pour respecter la contrainte mémoire (< 100 Ko).
  - **Fog (PC)** : Modèle Random Forest 24 classes (`model_24.joblib`, **1,52 Mo**) et extension ResNet18 (`resnet_letters.py`) couvrant les 26 lettres de l'alphabet A–Z.
- **Pipeline géométrique invariant** : Normalisation spatiale des 21 points clés de la main générant un vecteur enrichi de **82 caractéristiques géométriques** (distances, angles, proportions) insensible à la distance caméra-utilisateur.
- **Déploiement 100 % autonome** : Les poids du modèle ResNet18 (`best_model.pth`, 131 Mo) sont hébergés sur GitHub Releases (`Djennat/signbridge-models`, tag `v1.0-models`) et téléchargés automatiquement au premier lancement via `urllib.request`, sans dépendance à un service tiers (Hugging Face).

## Performances des Modèles

| Modèle / Composant | Cible | Taille | Classes | Performances / Latence |
| :--- | :--- | :--- | :--- | :--- |
| `model_optimise.joblib` (v1) | Fog / PC | 15,18 Mo (comp. sans perte float32 + joblib) | 175 signes | Top-1 : 55,31 % · Top-5 : 72,83 % |
| `model_27.joblib` (historique Jalon 3) | Fog / PC | 1,37 Mo | 27 classes (0–9 + 17 lettres) | Top-1 : 92,33 % · Top-5 : 99,60 % · F1 : 0,9072 · 55,93 ms |
| **`model_24.joblib` (final)** | **Fog / PC** | **1,52 Mo** | **24 classes** | **CV : 95,22 % (F1 0,9396) · Webcam (2 159 essais) : 79,34 % (F1 0,7883) · 55,98 ms** |
| **`model_edge_24.h` (micromlgen)** | **Edge (ESP32)** | **64,8 Ko** | **24 classes** | **Webcam (2 159 essais) : 71,14 % (F1 0,7043)** · `n_estimators=5, max_depth=8` |
| `model_edge.h` (historique Jalon 3) | Edge (ESP32) | 80,6 Ko | 27 classes | 98,68 % (test de réf. issu de l'entraînement) |
| `resnet_letters.py` (ResNet18) | Fog / PC | 131 Mo (Release) | 26 lettres (A–Z) | Sortie `(1, 26)` validée (`strict=True`) |

> **Note sur la compression et la comparaison Edge/Fog** : Le passage de `model_optimise.joblib` d'environ 797 Mo à 15,92 Mo (~50×) résulte d'une conversion des poids en `float32` et d'une compression `joblib` sans perte d'arbres ni de profondeur. Sur le même jeu de test webcam (**2 159 essais**, 24 classes), l'écart entre Fog (`model_24.joblib`, 79,34 %) et Edge (`model_edge_24.h`, 71,14 %) est de **−8,20 points**, dû à la réduction à 5 arbres pour tenir dans l'ESP32.

## Structure du Dépôt

```text
SignBridge-RealTime-Translation/
├── 02_Code_Source/
│   ├── ia/
│   │   ├── model_24.joblib          # Modèle Random Forest 24 classes final (1,52 Mo)
│   │   ├── classes_24.json          # Mapping des 24 classes de la démonstration
│   │   ├── train_and_export_24.py   # Script reproductible d'entraînement et d'export 24 classes
│   │   ├── model_27.joblib          # Modèle historique 27 classes (1,37 Mo)
│   │   ├── model_optimise.joblib    # Modèle historique 175 classes (compressé sans perte)
│   │   ├── classes_optimise.json    # Mapping des classes historiques
│   │   ├── resnet_letters.py        # Module ResNet18 A–Z (auto-téléchargement GitHub)
│   │   ├── inference.py             # Pipeline d'extraction des 82 features et prédiction
│   │   ├── features.py              # Fonctions de normalisation et d'extraction des 82 features
│   │   └── train_signbridge.ipynb   # Notebook d'entraînement et d'évaluation
│   └── edge/
│       ├── model_edge_24.h          # Modèle C++ embarqué 24 classes pour ESP32 (64,8 Ko)
│       ├── test_data_24.h           # 100 vecteurs de test 24 classes pour parité Wokwi
│       ├── edge_python_preds_24.txt # Prédictions de référence Python (24 classes)
│       ├── model_edge.h             # Modèle historique C++ 27 classes (80,6 Ko)
│       ├── test_data.h              # 100 vecteurs de test historiques
│       ├── predict_edge_python.py   # Script de référence Python
│       └── edge_python_preds.txt    # Prédictions de référence historiques
├── 04_Donnees/
│   ├── signbridge_336classes_63.csv # Jeu de données fusionné (336 classes, 63 coords)
│   └── testset_webcam.csv           # Jeu de test webcam multi-signeurs (2 159 essais, 24 classes)
└── README.md                        # Documentation générale du projet
