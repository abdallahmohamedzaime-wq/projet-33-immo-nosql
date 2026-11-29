import os
from datetime import datetime
from typing import Any, Optional
from bson import ObjectId
from bson.errors import InvalidId
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "immobilier_p33")


def get_collection():
    client = MongoClient(MONGO_URI)
    return client[DB_NAME]["annonces"]


def _serialize_doc(doc: dict[str, Any]) -> dict[str, Any]:
    """Convertit ObjectId et datetime en types simples (JSON / Streamlit)."""
    item = dict(doc)
    if "_id" in item:
        item["_id"] = str(item["_id"])
    if isinstance(item.get("date_publication"), datetime):
        item["date_publication"] = item["date_publication"].isoformat()
    if "distance_m" in item and isinstance(item["distance_m"], float):
        item["distance_m"] = round(item["distance_m"], 1)
    return item


def rechercher_par_rayon(
    lon: float,
    lat: float,
    rayon_km: float = 3.0,
    limite: int = 50,
) -> list[dict[str, Any]]:
    """Requête géospatiale ($geoNear) exploitant l'index 2dsphere."""
    col = get_collection()
    pipeline = [
        {
            "$geoNear": {
                "near": {"type": "Point", "coordinates": [lon, lat]},
                "distanceField": "distance_m",
                "maxDistance": rayon_km * 1000,
                "spherical": True,
            }
        },
        {"$limit": limite},
    ]
    return [_serialize_doc(doc) for doc in col.aggregate(pipeline)]


def rechercher_annonces_filtrees(
    quartier: Optional[str] = None,
    type_bien: Optional[str] = None,
    prix_min: Optional[int] = None,
    prix_max: Optional[int] = None,
    superficie_min: Optional[int] = None,
    caracteristique: Optional[str] = None,
    lon: Optional[float] = None,
    lat: Optional[float] = None,
    rayon_km: Optional[float] = None,
    limite: int = 100,
) -> list[dict[str, Any]]:
    """Filtres combinés (avec ou sans recherche géospatiale dans un rayon)."""
    col = get_collection()
    filtres: dict[str, Any] = {}

    if quartier and quartier != "Tous":
        filtres["quartier"] = quartier
    if type_bien and type_bien != "Tous":
        filtres["type_bien"] = type_bien
    if caracteristique and caracteristique != "Toutes":
        filtres["caracteristiques"] = caracteristique

    if prix_min is not None or prix_max is not None:
        filtres["prix"] = {}
        if prix_min is not None:
            filtres["prix"]["$gte"] = prix_min
        if prix_max is not None:
            filtres["prix"]["$lte"] = prix_max

    if superficie_min is not None:
        filtres["superficie_m2"] = {"$gte": superficie_min}

    # Si un centre (lon, lat) et un rayon sont fournis, on utilise $geoNear + query
    if lon is not None and lat is not None and rayon_km is not None:
        pipeline: list[dict[str, Any]] = [
            {
                "$geoNear": {
                    "near": {"type": "Point", "coordinates": [lon, lat]},
                    "distanceField": "distance_m",
                    "maxDistance": rayon_km * 1000,
                    "spherical": True,
                    "query": filtres,
                }
            },
            {"$limit": limite},
        ]
        return [_serialize_doc(doc) for doc in col.aggregate(pipeline)]

    cursor = col.find(filtres).sort("prix", 1).limit(limite)
    return [_serialize_doc(doc) for doc in cursor]


def stats_par_quartier() -> list[dict[str, Any]]:
    """Pipeline d'agrégation : statistiques de prix et prix moyen au m² par quartier."""
    col = get_collection()
    pipeline = [
        {
            "$match": {
                "prix": {"$gt": 0},
                "superficie_m2": {"$gt": 0},
            }
        },
        {
            "$addFields": {
                "prix_m2": {"$divide": ["$prix", "$superficie_m2"]}
            }
        },
        {
            "$group": {
                "_id": "$quartier",
                "nb_annonces": {"$sum": 1},
                "prix_moyen": {"$avg": "$prix"},
                "prix_min": {"$min": "$prix"},
                "prix_max": {"$max": "$prix"},
                "prix_m2_moyen": {"$avg": "$prix_m2"},
            }
        },
        {
            "$project": {
                "_id": 0,
                "quartier": "$_id",
                "nb_annonces": 1,
                "prix_moyen": {"$round": ["$prix_moyen", 0]},
                "prix_min": 1,
                "prix_max": 1,
                "prix_m2_moyen": {"$round": ["$prix_m2_moyen", 0]},
            }
        },
        {"$sort": {"prix_m2_moyen": -1}},
    ]
    return list(col.aggregate(pipeline))


def stats_par_type() -> list[dict[str, Any]]:
    """Pipeline d'agrégation : répartition et prix moyen par type de bien."""
    col = get_collection()
    pipeline = [
        {
            "$group": {
                "_id": "$type_bien",
                "nb_annonces": {"$sum": 1},
                "prix_moyen": {"$avg": "$prix"},
                "superficie_moyenne": {"$avg": "$superficie_m2"},
            }
        },
        {
            "$project": {
                "_id": 0,
                "type_bien": "$_id",
                "nb_annonces": 1,
                "prix_moyen": {"$round": ["$prix_moyen", 0]},
                "superficie_moyenne": {"$round": ["$superficie_moyenne", 1]},
            }
        },
        {"$sort": {"nb_annonces": -1}},
    ]
    return list(col.aggregate(pipeline))


def ajouter_annonce(annonce_data: dict[str, Any]) -> dict[str, Any]:
    col = get_collection()
    doc = dict(annonce_data)
    doc.setdefault("date_publication", datetime.now())
    res = col.insert_one(doc)
    created = col.find_one({"_id": res.inserted_id})
    return _serialize_doc(created)


def modifier_annonce(annonce_id: str, mises_a_jour: dict[str, Any]) -> Optional[dict[str, Any]]:
    col = get_collection()
    try:
        oid = ObjectId(annonce_id)
    except InvalidId:
        return None
    if not mises_a_jour:
        return None
    res = col.find_one_and_update(
        {"_id": oid},
        {"$set": mises_a_jour},
        return_document=True,
    )
    return _serialize_doc(res) if res else None


def supprimer_annonce(annonce_id: str) -> bool:
    col = get_collection()
    try:
        oid = ObjectId(annonce_id)
    except InvalidId:
        return False
    res = col.delete_one({"_id": oid})
    return res.deleted_count == 1