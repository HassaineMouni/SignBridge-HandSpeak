# Fake News & Content Integrity Detector

Dashboard Streamlit pour ton projet de détection de fake news : prédiction
FAKE/REAL, sentiment, émotion, détection de manipulation, et un Trust Score
global (0-100) coloré en vert/orange/rouge.

## 1. Fichiers du projet

```
fake_news_app/
├── app.py                  <- le code principal (tout est dedans)
├── requirements.txt        <- librairies nécessaires
└── .streamlit/
    └── config.toml         <- thème sombre du dashboard
```

Place ton fichier `socialmedia_model.pkl` (ton vrai modèle entraîné) dans le
même dossier que `app.py`. Si tu ne l'as pas encore, ce n'est pas grave : le
code fonctionne quand même grâce à un modèle de démo intégré (tu verras un
petit badge "Demo mode" dans la barre latérale qui te le rappelle).

## 2. Installation (une seule fois)

Ouvre un terminal dans le dossier `fake_news_app/` et tape :

```bash
pip install -r requirements.txt
```

## 3. Lancer l'application

Toujours dans le même dossier :

```bash
streamlit run app.py
```

Une page va s'ouvrir automatiquement dans ton navigateur (sinon, ouvre
l'adresse affichée dans le terminal, généralement `http://localhost:8501`).
C'est ça, "voir" le travail : ce n'est pas un fichier qu'on ouvre comme un
PDF, c'est une mini application web qui tourne sur ton ordinateur.

## 4. Utilisation

1. Colle un article ou un post dans la zone de texte (ou clique sur
   "Load Clickbait Sample" / "Load Neutral Sample" pour tester avec un
   exemple tout prêt).
2. Clique sur "🔍 Analyze Text".
3. Les résultats apparaissent : verdict FAKE/REAL avec confiance, sentiment,
   émotion dominante, score de manipulation, et la jauge de Trust Score avec
   les graphiques.

## 5. Brancher ton vrai modèle ML

Dans `app.py`, cherche les commentaires `# >>> REPLACE ME` :
- `load_model()` charge déjà `socialmedia_model.pkl` automatiquement s'il est
  présent — tu n'as rien à changer ici.
- `extract_ml_features()` : remplace les features heuristiques par la sortie
  de ton vrai vectorizer/scaler (ex. `tfidf.transform([text])`).
- `analyze_sentiment()` / `detect_emotion()` : remplace les lexiques par tes
  vrais modèles de sentiment/émotion si tu en as.

Le reste de l'interface (cartes, couleurs, graphiques, Trust Score) n'a pas
besoin d'être modifié, il s'adapte automatiquement aux nouvelles valeurs.
