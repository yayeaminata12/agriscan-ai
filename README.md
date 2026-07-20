# 🥔 AgriScan AI

Application web de détection des maladies des feuilles de pomme de terre à partir d'une photo, avec authentification, analyse IA et historique.

## Structure du projet

```
agriscan-ai/
├── app.py                  # Application Flask (routes, auth, DB)
├── model/
│   ├── potato_disease_model.h5   # ⚠️ à ajouter (exporté depuis le notebook Colab)
│   └── labels.json               # Mapping classe → nom de maladie
├── utils/
│   └── model_utils.py      # Chargement du modèle + prédiction
├── templates/               # Pages HTML (Jinja2 + Bootstrap)
├── static/
│   ├── css/style.css
│   ├── js/main.js
│   └── uploads/            # Images envoyées par les utilisateurs
├── database/                # Base SQLite (créée automatiquement)
└── requirements.txt
```

## Installation

```bash
# 1. Créer un environnement virtuel
python -m venv venv
source venv/bin/activate      # sur Windows : venv\Scripts\activate

# 2. Installer les dépendances
pip install -r requirements.txt

# 3. Ajouter le modèle entraîné
#    Copie potato_disease_model.h5 et labels.json (générés par le notebook Colab)
#    dans le dossier model/

# 4. Lancer l'application
python app.py
```

L'application sera accessible sur **http://127.0.0.1:5000**

## Fonctionnement sans modèle (mode démo)

Si `model/potato_disease_model.h5` est absent, l'application fonctionne quand même :
elle génère des prédictions aléatoires pour te permettre de tester tout le reste
(inscription, connexion, upload, historique) sans attendre l'entraînement du modèle.

## Fonctionnalités

- ✅ Inscription / Connexion (Flask-Login)
- ✅ Upload d'image (drag & drop)
- ✅ Analyse IA (TensorFlow/Keras)
- ✅ Résultat détaillé avec score de confiance + recommandations
- ✅ Historique des analyses par utilisateur

## Prochaines étapes possibles

- Ajouter d'autres cultures que la pomme de terre
- Génération de rapports PDF
- Statistiques agricoles (dashboard avancé)
- Application mobile
