# SignBridge — Traduction de la Langue des Signes en Temps Réel

**SignBridge** est un système d'intelligence artificielle dédié à la reconnaissance et à la traduction en temps réel de la langue des signes (ASL) à partir de flux vidéo. Conçu autour d'une architecture hybride **Edge (ESP32)** et **Fog (PC)**, il repose sur l'extraction de repères anatomiques par vision par ordinateur couplée à des modèles optimisés, ainsi qu'à un module de vision dédié pour l'alphabet complet A–Z.

---

## Objectifs et Fonctionnalités

- **Reconnaissance en temps réel :** Détection fluide des gestes de la main via webcam ou flux vidéo standard.
- **Architecture duale Edge / Fog :**
  - **Edge (ESP32 / Wokwi) :** Modèle Random Forest ultra-compact (`model_edge.h`, **80,6 Ko**) exporté via `micromlgen` pour respecter la contrainte mémoire (< 100 Ko).
  - **Fog (PC) :** Modèle Random Forest **27 classes** (`model_27.joblib`, **1,37 Mo**) et extension **ResNet18** (`resnet_letters.py`) couvrant les **26 lettres de l'alphabet A–Z**.
- **Pipeline géométrique invariant :** Normalisation spatiale des 21 points clés de la main générant un vecteur enrichi de **82 caractéristiques géométriques** (distances, angles, proportions) insensible à la distance caméra-utilisateur.
- **Déploiement 100 % autonome :** Les poids du modèle ResNet18 (`best_model.pth`, 131 Mo) sont hébergés sur **GitHub Releases** (`Djennat/signbridge-models`, tag `v1.0-models`) et téléchargés automatiquement au premier lancement via `urllib.request`, sans dépendance à un service tiers (Hugging Face).

---

## Performances des Modèles

| Modèle / Composant | Cible | Taille | Classes | Performances / Latence |
| :--- | :--- | :--- | :--- | :--- |
| **`model_optimise.joblib`** *(v1)* | Fog / PC | 15,18 Mo | 175 signes | Top-1 : 55,31 % · Top-5 : 72,83 % |
| **`model_27.joblib`** *(standardisé)* | Fog / PC | **1,37 Mo** | 27 classes (0–9 + 17 lettres) | Top-1 : **92,33 %** · Top-5 : **99,60 %** · F1 : **0,9072** · 55,93 ms |
| **`model_edge.h`** *(micromlgen)* | Edge (ESP32) | **80,6 Ko** | 27 classes | **98,68 %** (test de réf.) · `n_estimators=5, max_depth=8` |
| **`resnet_letters.py`** *(ResNet18)* | Fog / PC | 131 Mo *(Release)* | 26 lettres (A–Z) | Sortie `(1, 26)` validée (`strict=True`) |

---

## Structure du Dépôt

```text
SignBridge-RealTime-Translation/
├── 02_Code_Source/
│   ├── ia/
│   │   ├── model_27.joblib          # Modèle Random Forest 27 classes (1,37 Mo)
│   │   ├── model_optimise.joblib    # Modèle historique 175 classes
│   │   ├── classes_optimise.json    # Mapping des classes reconnues
│   │   ├── resnet_letters.py        # Module ResNet18 A–Z (auto-téléchargement GitHub)
│   │   ├── test_webcam.py           # Script de test en temps réel via webcam
│   │   ├── inference.py             # Pipeline d'extraction des 82 features et prédiction
│   │   └── train_signbridge.ipynb   # Notebook d'entraînement et d'évaluation
│   └── edge/
│       ├── model_edge.h             # Modèle C++ embarqué pour ESP32 (80,6 Ko)
│       ├── test_data.h              # 100 vecteurs de test pour parité Wokwi
│       ├── predict_edge_python.py   # Script de référence Python
│       └── edge_python_preds.txt    # Prédictions de référence pour validation ESP32
├── 04_Donnees/
│   └── signbridge_336classes_63.csv # Jeu de données fusionné (336 classes, 63 coords)
└── README.md                        # Documentation générale du projet
