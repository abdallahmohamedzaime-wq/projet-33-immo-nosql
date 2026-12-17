# Projet 33 — Application de Recherche Immobilière Géolocalisée (MongoDB)

Application web développée en binôme exploitant **MongoDB** (index géospatial `2dsphere`, requêtes `$geoNear`, filtres combinés et pipelines d'agrégation), une API **FastAPI** et une interface interactive **Streamlit** avec carte **Folium**.

## Architecture du projet

- `data/generate_data.py` : génération des données fictives immobilières au format GeoJSON et création des index (`2dsphere` sur `localisation` et index composé).
- `backend/queries.py` : requêtes NoSQL (`$geoNear`, filtres combinés, agrégations par quartier et par type de bien, opérations CRUD).
- `backend/main.py` : API REST FastAPI avec validation Pydantic et gestion des erreurs.
- `frontend/app.py` : interface Streamlit (recherche par rayon avec cercle sur la carte Folium (qui s'appuie sur Leaflet pour le rendu cartographique interactif) , filtres combinés, statistiques par quartier et formulaire d'ajout d'annonce).
- `.env` : variables d'environnement locales (`MONGO_URI`, `DB_NAME`, `API_URL`).

## Installation et lancement

1. **Activer l'environnement virtuel** :
   ```powershell
   .venv\Scripts\activate
