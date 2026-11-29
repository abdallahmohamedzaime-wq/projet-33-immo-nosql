import os
import random
from datetime import datetime, timedelta
from dotenv import load_dotenv
from pymongo import MongoClient, GEOSPHERE

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "immobilier_p33")

QUARTIERS = [
    {"nom": "Centre-Ville", "lat": 32.8811, "lon": -6.9063, "prix_m2_base": 9500},
    {"nom": "Quartier Administratif", "lat": 32.8865, "lon": -6.9010, "prix_m2_base": 8800},
    {"nom": "Quartier Universitaire", "lat": 32.8930, "lon": -6.9150, "prix_m2_base": 7200},
    {"nom": "Hay Al Amal", "lat": 32.8740, "lon": -6.9180, "prix_m2_base": 6800},
    {"nom": "Zone Résidentielle Nord", "lat": 32.8980, "lon": -6.8950, "prix_m2_base": 10500},
]

TYPES_BIENS = ["appartement", "maison", "villa", "studio", "duplex"]
EQUIPEMENTS = ["balcon", "ascenseur", "parking", "climatisation", "terrasse", "jardin", "securite"]


def generer_annonces(nb=120):
    random.seed(42)
    annonces = []

    for i in range(1, nb + 1):
        quartier = random.choice(QUARTIERS)
        type_bien = random.choice(TYPES_BIENS)

        if type_bien == "studio":
            superficie = random.randint(28, 50)
            pieces = 1
            chambres = 1
        elif type_bien == "appartement":
            superficie = random.randint(55, 130)
            pieces = random.randint(2, 5)
            chambres = max(1, pieces - 1)
        elif type_bien == "duplex":
            superficie = random.randint(110, 180)
            pieces = random.randint(4, 6)
            chambres = random.randint(3, 4)
        else:  # maison ou villa
            superficie = random.randint(140, 320)
            pieces = random.randint(5, 8)
            chambres = random.randint(3, 6)

        variation = random.uniform(0.85, 1.20)
        prix = int(round(superficie * quartier["prix_m2_base"] * variation, -3))

        # Décalage GPS léger autour du centre du quartier (~1 à 2 km)
        lat = round(quartier["lat"] + random.uniform(-0.012, 0.012), 6)
        lon = round(quartier["lon"] + random.uniform(-0.012, 0.012), 6)

        nb_equip = random.randint(1, 4)
        caracteristiques = random.sample(EQUIPEMENTS, nb_equip)

        date_pub = datetime.now() - timedelta(days=random.randint(0, 60))

        annonce = {
            "reference": f"IMM-{i:04d}",
            "titre": f"{type_bien.capitalize()} {pieces} pièces - {quartier['nom']}",
            "type_bien": type_bien,
            "quartier": quartier["nom"],
            "prix": prix,
            "superficie_m2": superficie,
            "pieces": pieces,
            "chambres": chambres,
            "caracteristiques": caracteristiques,
            "statut": random.choices(["disponible", "reserve"], weights=[0.88, 0.12])[0],
            "date_publication": date_pub,
            "localisation": {
                "type": "Point",
                "coordinates": [lon, lat],  # Toujours [longitude, latitude] en GeoJSON
            },
        }
        annonces.append(annonce)

    return annonces


def main():
    client = MongoClient(MONGO_URI)
    db = client[DB_NAME]
    collection = db["annonces"]

    # Nettoyage avant réinsertion pour garder un jeu propre et reproductible
    collection.drop()

    annonces = generer_annonces(120)
    result = collection.insert_many(annonces)
    print(f"{len(result.inserted_ids)} annonces insérées dans '{DB_NAME}.annonces'.")

    # Création des index obligatoires (géospatial + filtres fréquents)
    collection.create_index([("localisation", GEOSPHERE)])
    collection.create_index([("quartier", 1), ("prix", 1)])
    print("Index '2dsphere' sur 'localisation' et index composé créés avec succès.")


if __name__ == "__main__":
    main()