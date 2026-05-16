# BipolarAssist — Setup Guide

## Structure requise
```
bipolarassist/
├── app.py
├── best_bipolar_model.pkl   ← COPIER TON MODÈLE ICI
├── requirements.txt
├── run.bat                  (Windows)
├── run.sh                   (Mac/Linux)
├── templates/
│   └── index.html
└── static/
    ├── script.js
    └── style.css            ← COPIER TON FICHIER CSS ICI
```

## Installation et lancement

### Windows
```
run.bat
```

### Mac / Linux
```bash
chmod +x run.sh
./run.sh
```

### Manuel
```bash
pip install -r requirements.txt
python app.py
```

## Accès
Ouvrir le navigateur sur : **http://localhost:5000**

## Fix appliqué
L'erreur "Failed to fetch" était causée par l'URL absolue
`http://localhost:5000/predict` dans script.js.
Corrigée en URL relative `/predict` — le navigateur
utilise automatiquement le bon host et port.
