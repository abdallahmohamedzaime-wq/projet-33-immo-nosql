from typing import Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from backend.queries import (
    ajouter_annonce,
    modifier_annonce,
    rechercher_annonces_filtrees,
    rechercher_par_rayon,
    stats_par_quartier,
    stats_par_type,
    supprimer_annonce,
)

app = FastAPI(
    title="API Recherche Immobilière Géolocalisée - Projet 33",
    description="API REST connectée à MongoDB (index 2dsphere, filtres combinés et agrégations).",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class LocalisationGeoJSON(BaseModel):
    type: str = Field(default="Point")
    coordinates: list[float] = Field(..., min_length=2, max_length=2)

    @field_validator("type")
    @classmethod
    def verifier_type_geojson(cls, v: str) -> str:
        if v != "Point":
            raise ValueError("Le champ 'type' de localisation doit être 'Point'.")
        return v

    @field_validator("coordinates")
    @classmethod
    def verifier_coordonnees(cls, coords: list[float]) -> list[float]:
        lon, lat = coords[0], coords[1]
        if not (-180.0 <= lon <= 180.0):
            raise ValueError("La longitude doit être comprise entre -180 et 180.")
        if not (-90.0 <= lat <= 90.0):
            raise ValueError("La latitude doit être comprise entre -90 et 90.")
        return coords


class AnnonceCreate(BaseModel):
    reference: str = Field(..., min_length=2, max_length=30)
    titre: str = Field(..., min_length=3, max_length=120)
    type_bien: str = Field(...)
    quartier: str = Field(..., min_length=2, max_length=80)
    prix: int = Field(..., gt=0)
    superficie_m2: int = Field(..., gt=0)
    pieces: int = Field(..., ge=1, le=30)
    chambres: int = Field(..., ge=0, le=25)
    caracteristiques: list[str] = Field(default_factory=list)
    statut: str = Field(default="disponible")
    localisation: LocalisationGeoJSON


class AnnonceUpdate(BaseModel):
    titre: Optional[str] = Field(default=None, min_length=3, max_length=120)
    prix: Optional[int] = Field(default=None, gt=0)
    superficie_m2: Optional[int] = Field(default=None, gt=0)
    statut: Optional[str] = Field(default=None)
    caracteristiques: Optional[list[str]] = Field(default=None)


@app.get("/")
def accueil() -> dict[str, str]:
    return {"message": "API Projet 33 opérationnelle. Consultez /docs pour tester les routes."}


@app.get("/annonces")
def lister_ou_filtrer_annonces(
    quartier: Optional[str] = Query(default=None),
    type_bien: Optional[str] = Query(default=None),
    prix_min: Optional[int] = Query(default=None, ge=0),
    prix_max: Optional[int] = Query(default=None, ge=0),
    superficie_min: Optional[int] = Query(default=None, ge=0),
    caracteristique: Optional[str] = Query(default=None),
    lon: Optional[float] = Query(default=None, ge=-180.0, le=180.0),
    lat: Optional[float] = Query(default=None, ge=-90.0, le=90.0),
    rayon_km: Optional[float] = Query(default=None, gt=0, le=100.0),
    limite: int = Query(default=100, ge=1, le=500),
):
    if prix_min is not None and prix_max is not None and prix_min > prix_max:
        raise HTTPException(status_code=400, detail="prix_min ne peut pas être supérieur à prix_max.")

    if (lon is not None or lat is not None or rayon_km is not None) and not (
        lon is not None and lat is not None and rayon_km is not None
    ):
        raise HTTPException(
            status_code=400,
            detail="Pour une recherche par rayon, fournissez ensemble lon, lat et rayon_km.",
        )

    resultats = rechercher_annonces_filtrees(
        quartier=quartier,
        type_bien=type_bien,
        prix_min=prix_min,
        prix_max=prix_max,
        superficie_min=superficie_min,
        caracteristique=caracteristique,
        lon=lon,
        lat=lat,
        rayon_km=rayon_km,
        limite=limite,
    )
    return {"total": len(resultats), "annonces": resultats}


@app.get("/annonces/rayon")
def recherche_geospatiale(
    lon: float = Query(..., ge=-180.0, le=180.0),
    lat: float = Query(..., ge=-90.0, le=90.0),
    rayon_km: float = Query(default=3.0, gt=0, le=100.0),
    limite: int = Query(default=50, ge=1, le=200),
):
    resultats = rechercher_par_rayon(lon=lon, lat=lat, rayon_km=rayon_km, limite=limite)
    return {"total": len(resultats), "rayon_km": rayon_km, "annonces": resultats}


@app.get("/stats/quartiers")
def statistiques_quartiers():
    return {"statistiques": stats_par_quartier()}


@app.get("/stats/types")
def statistiques_types():
    return {"statistiques": stats_par_type()}


@app.post("/annonces", status_code=201)
def creer_annonce(annonce: AnnonceCreate):
    creee = ajouter_annonce(annonce.model_dump())
    return {"message": "Annonce ajoutée avec succès.", "annonce": creee}


@app.patch("/annonces/{annonce_id}")
def maj_annonce(annonce_id: str, payload: AnnonceUpdate):
    donnees = payload.model_dump(exclude_none=True)
    if not donnees:
        raise HTTPException(status_code=400, detail="Aucune donnée valide à mettre à jour.")
    modifiee = modifier_annonce(annonce_id, donnees)
    if not modifiee:
        raise HTTPException(status_code=404, detail="Annonce introuvable ou identifiant invalide.")
    return {"message": "Annonce mise à jour.", "annonce": modifiee}


@app.delete("/annonces/{annonce_id}")
def effacer_annonce(annonce_id: str):
    supprimee = supprimer_annonce(annonce_id)
    if not supprimee:
        raise HTTPException(status_code=404, detail="Annonce introuvable ou identifiant invalide.")
    return {"message": "Annonce supprimée avec succès."}