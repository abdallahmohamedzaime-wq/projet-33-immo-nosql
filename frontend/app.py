import os
import folium
import pandas as pd
import requests
import streamlit as st
from dotenv import load_dotenv
from streamlit_folium import st_folium

load_dotenv()

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

QUARTIERS_CENTRES = {
    "Centre-Ville": (32.8811, -6.9063),
    "Quartier Administratif": (32.8865, -6.9010),
    "Quartier Universitaire": (32.8930, -6.9150),
    "Hay Al Amal": (32.8740, -6.9180),
    "Zone Résidentielle Nord": (32.8980, -6.8950),
}

st.set_page_config(
    page_title="Immobilier Géolocalisé - Projet 33",
    layout="wide",
)

st.title("Application de Recherche Immobilière Géolocalisée (MongoDB)")
st.caption("Projet 33 — Recherche par rayon (index 2dsphere), filtres combinés et statistiques par quartier")

# Barre latérale : filtres et recherche géospatiale
st.sidebar.header("Filtres & Géolocalisation")

activer_rayon = st.sidebar.checkbox("Rechercher dans un rayon géographique", value=True)
centre_nom = st.sidebar.selectbox("Point de référence", list(QUARTIERS_CENTRES.keys()))
lat_defaut, lon_defaut = QUARTIERS_CENTRES[centre_nom]

lat = st.sidebar.number_input("Latitude", value=float(lat_defaut), format="%.6f")
lon = st.sidebar.number_input("Longitude", value=float(lon_defaut), format="%.6f")
rayon_km = st.sidebar.slider("Rayon de recherche (km)", min_value=0.5, max_value=10.0, value=2.5, step=0.5)

st.sidebar.divider()

quartier_choisi = st.sidebar.selectbox("Quartier", ["Tous"] + list(QUARTIERS_CENTRES.keys()))
type_choisi = st.sidebar.selectbox(
    "Type de bien",
    ["Tous", "appartement", "maison", "villa", "studio", "duplex"],
)
prix_max = st.sidebar.number_input("Budget maximum (MAD)", min_value=0, value=3000000, step=100000)
superficie_min = st.sidebar.number_input("Superficie minimum (m²)", min_value=0, value=40, step=10)
equip_choisi = st.sidebar.selectbox(
    "Caractéristique",
    ["Toutes", "balcon", "ascenseur", "parking", "climatisation", "terrasse", "jardin", "securite"],
)

params = {
    "prix_max": prix_max if prix_max > 0 else None,
    "superficie_min": superficie_min if superficie_min > 0 else None,
    "limite": 150,
}
if quartier_choisi != "Tous":
    params["quartier"] = quartier_choisi
if type_choisi != "Tous":
    params["type_bien"] = type_choisi
if equip_choisi != "Toutes":
    params["caracteristique"] = equip_choisi
if activer_rayon:
    params["lat"] = lat
    params["lon"] = lon
    params["rayon_km"] = rayon_km

# Nettoyage des paramètres None
params = {k: v for k, v in params.items() if v is not None}

try:
    resp = requests.get(f"{API_URL}/annonces", params=params, timeout=10)
    resp.raise_for_status()
    annonces = resp.json().get("annonces", [])

    resp_stats = requests.get(f"{API_URL}/stats/quartiers", timeout=10)
    resp_stats.raise_for_status()
    stats_quartiers = resp_stats.json().get("statistiques", [])
except requests.RequestException as exc:
    st.error(f"Impossible de joindre l'API FastAPI ({API_URL}). Vérifiez qu'Uvicorn est lancé. Détail : {exc}")
    st.stop()

# Indicateurs principaux
col1, col2, col3 = st.columns(3)
col1.metric("Biens correspondants", len(annonces))
if annonces:
    prix_moy = int(sum(a["prix"] for a in annonces) / len(annonces))
    surf_moy = round(sum(a["superficie_m2"] for a in annonces) / len(annonces), 1)
else:
    prix_moy = 0
    surf_moy = 0
col2.metric("Prix moyen affiché", f"{prix_moy:,} MAD".replace(",", " "))
col3.metric("Superficie moyenne", f"{surf_moy} m²")

# Carte interactive + liste des annonces
col_carte, col_liste = st.columns([3, 2])

with col_carte:
    st.subheader("Carte interactive des annonces")
    carte = folium.Map(location=[lat, lon], zoom_start=13)

    if activer_rayon:
        folium.Circle(
            location=[lat, lon],
            radius=rayon_km * 1000,
            color="#1f77b4",
            fill=True,
            fill_opacity=0.12,
            popup=f"Rayon : {rayon_km} km",
        ).add_to(carte)

        folium.Marker(
            location=[lat, lon],
            popup="Point de recherche",
            icon=folium.Icon(color="red", icon="info-sign"),
        ).add_to(carte)

    for a in annonces:
        coords = a.get("localisation", {}).get("coordinates", [])
        if len(coords) == 2:
            a_lon, a_lat = coords[0], coords[1]
            popup_html = (
                f"<b>{a.get('titre')}</b><br>"
                f"Prix : {a.get('prix'):,} MAD<br>"
                f"Surface : {a.get('superficie_m2')} m²<br>"
                f"Quartier : {a.get('quartier')}"
            ).replace(",", " ")
            folium.Marker(
                location=[a_lat, a_lon],
                popup=popup_html,
                tooltip=f"{a.get('reference')} - {a.get('prix'):,} MAD".replace(",", " "),
                icon=folium.Icon(color="blue", icon="home"),
            ).add_to(carte)

    st_folium(carte, width="100%", height=460, returned_objects=[])

with col_liste:
    st.subheader("Annonces trouvées")
    if annonces:
        df_annonces = pd.DataFrame(
            [
                {
                    "Réf": a.get("reference"),
                    "Titre": a.get("titre"),
                    "Quartier": a.get("quartier"),
                    "Prix (MAD)": a.get("prix"),
                    "Surface (m²)": a.get("superficie_m2"),
                    "Dist. (m)": a.get("distance_m", "-"),
                }
                for a in annonces
            ]
        )
        st.dataframe(df_annonces, use_container_width=True, height=460)
    else:
        st.info("Aucune annonce ne correspond à ces critères. Élargissez le rayon ou le budget.")

# Section statistiques par quartier (pipeline d'agrégation MongoDB)
st.divider()
st.subheader("Statistiques des prix par quartier (Agrégation MongoDB)")
if stats_quartiers:
    df_stats = pd.DataFrame(stats_quartiers)
    st.dataframe(df_stats, use_container_width=True)
    if "quartier" in df_stats.columns and "prix_m2_moyen" in df_stats.columns:
        st.bar_chart(df_stats.set_index("quartier")["prix_m2_moyen"])
else:
    st.warning("Aucune statistique disponible.")