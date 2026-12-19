# Yoonu Fleet : suivi de flotte et contrôle du carburant

Projet de portfolio Yoonu Data. Données fictives incluses (`data/flotte_carburant_FICTIF.csv`).

## Lancer en local
```bash
python -m venv .venv
# Windows : .venv\Scripts\activate    |    Mac/Linux : source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Format du fichier importé
Colonnes obligatoires : `Date, Immatriculation, Type_vehicule, Zone, Km_parcourus, Litres, Montant_FCFA`.
Colonnes facultatives : `Chauffeur, Station`.

## Mettre en ligne (gratuit)
1. Dépôt GitHub (public pour un portfolio : seules des données fictives y figurent).
2. share.streamlit.io, connecter GitHub, choisir le dépôt et `app.py`.
3. Limites : mise en veille après inactivité et ressources limitées ; vérifier les conditions actuelles sur le site de Streamlit.
