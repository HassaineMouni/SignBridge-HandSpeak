# ia
# SignBridge — Traduction de la Langue des Signes en Temps Réel

**SignBridge** est un système d'intelligence artificielle dédié à la reconnaissance et à la traduction en temps réel de la langue des signes (ASL) à partir de flux vidéo. Conçu pour être léger, rapide et déployable sans GPU, il repose sur l'extraction de repères anatomiques par vision par ordinateur couplée à un modèle d'apprentissage automatique optimisé.

---

## Objectifs et Fonctionnalités

* **Reconnaissance en temps réel :** Détection fluide des gestes de la main via webcam ou flux vidéo standard.
* **Architecture légère et portable :** Modèle compressé à **27,43 Mo** (précision `float32` + compression `joblib`), permettant une exécution rapide sur CPU standard et une intégration directe sur le web ou en local.
* **Pipeline géométrique invariant :** Normalisation spatiale des points clés de la main (21 landmarks) générant un vecteur enrichi de **82 caractéristiques géométriques** (distances, angles, proportions) insensible à la distance caméra-utilisateur.
* **Couverture étendue :** Entraîné sur **336 classes** issues d'un jeu de données fusionné et optimisé pour **175 signes actifs** haute fiabilité.

---

## Performances du Modèle

| Métrique / Caractéristique | Valeur |
| :--- | :--- |
| **Algorithme** | Random Forest Classifier (`n_estimators=250`) |
| **Précision Top-1** | **55,31 %** |
| **Précision Top-5** | **72,83 %** |
| **Vecteur d'entrée** | 82 features géométriques normalisées |
| **Taille du modèle optimisé** | **27,43 Mo** (`model_optimise.joblib`) |
| **Latence d'inférence** | Temps réel (< 15 ms / frame sur CPU) |

---

## Structure du Dépôt

```text
SignBridge-RealTime-Translation/
├── 02_Code_Source/
│   └── ia/
│       ├── model_optimise.joblib      # Modèle Random Forest compressé (27,43 Mo)
│       ├── classes_optimise.json      # Mapping des 175 classes reconnues
│       ├── inference.py               # Pipeline d'extraction des 82 features et prédiction
│       └── train_signbridge.ipynb     # Notebook complet d'entraînement et d'évaluation
├── 04_Donnees/
│   └── signbridge_336classes_63.csv   # Jeu de données fusionné (336 classes, 63 coordonnées brutes)
└── README.md                          # Documentation générale du projet
