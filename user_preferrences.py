import re
import pandas as pd
from recombee_api_client.api_client import RecombeeClient, Region
from recombee_api_client.api_requests import (
    AddDetailView,
    AddRating,
    AddUser,
    AddUserProperty,
    Batch,
    RecommendItemsToUser,
    SetUserValues,
)
from recombee_api_client.exceptions import APIException

DB_NAME = "dinematch-dev"
PRIVATE_TOKEN = "REDACTED"
PATH_DATASET = "Dataset.csv"

client = RecombeeClient(DB_NAME, PRIVATE_TOKEN, region=Region.EU_WEST)


def normalize_item_id(raw_id) -> str:
    return re.sub(r"[^a-zA-Z0-9_\-:@\.\$]", "_", str(raw_id).strip())


def main():
    try:
        df = pd.read_csv(PATH_DATASET)
    except FileNotFoundError:
        print(f"Eroare: Fișierul '{PATH_DATASET}' nu a fost găsit.")
        return

    df = df.drop_duplicates(subset=["Restaurant ID"])
    restaurant_ids = [normalize_item_id(x) for x in df["Restaurant ID"].tolist()]

    if len(restaurant_ids) < 6:
        print("Prea puține restaurante în dataset pentru testul de interacțiuni.")
        return

    # 1. Proprietăți pe Users
    client.send(
        Batch([
            AddUserProperty("city", "string"),
            AddUserProperty("preferred_price_range", "int"),
            AddUserProperty("preferred_cuisines", "set"),
        ])
    )

    # 2. Utilizatori de test (inclusiv user_cold_start fără interacțiuni)
    users = [
        {"id": "user_1", "city": "New Delhi", "price": 2, "cuisines": ["Italian", "Mediterranean"]},
        {"id": "user_2", "city": "New Delhi", "price": 2, "cuisines": ["Italian", "Pizza"]},
        {"id": "user_3", "city": "Makati City", "price": 3, "cuisines": ["Japanese", "Sushi"]},
        {"id": "user_cold_start", "city": "New Delhi", "price": 2, "cuisines": ["Italian"]},
    ]

    user_reqs = []
    for u in users:
        user_reqs.append(AddUser(u["id"]))
        user_reqs.append(
            SetUserValues(
                u["id"],
                {
                    "city": u["city"],
                    "preferred_price_range": u["price"],
                    "preferred_cuisines": u["cuisines"],
                },
                cascade_create=True,
            )
        )

    client.send(Batch(user_reqs))
    print("Utilizatorii au fost adăugați / actualizați.")

    # 3. Interacțiuni sintetice pe ID-uri reale de restaurante
    r0, r1, r2, r3, r4 = restaurant_ids[:5]
    interactions = [
        AddDetailView("user_1", r0, cascade_create=True),
        AddRating("user_1", r0, rating=1.0, cascade_create=True),
        AddDetailView("user_1", r1, cascade_create=True),
        AddRating("user_1", r1, rating=0.8, cascade_create=True),

        AddDetailView("user_2", r0, cascade_create=True),
        AddRating("user_2", r0, rating=0.9, cascade_create=True),
        AddDetailView("user_2", r2, cascade_create=True),
        AddRating("user_2", r2, rating=1.0, cascade_create=True),

        AddDetailView("user_3", r3, cascade_create=True),
        AddRating("user_3", r3, rating=1.0, cascade_create=True),
        AddDetailView("user_3", r4, cascade_create=True),
    ]

    try:
        responses = client.send(Batch(interactions))
        errors = [r for r in responses if r.get("code") not in (200, 201)]
        print(f"Interacțiuni trimise: {len(interactions)} | Erori: {len(errors)}")
        if errors:
            print("Prima eroare:", errors[0])
    except APIException as e:
        print("Eroare API la interacțiuni:", e)
        return

    # 4. Test recomandări pentru user_1 (cu filtru) și user_cold_start (fără filtru)
    try:
        rec_active = client.send(
            RecommendItemsToUser(
                "user_1",
                count=5,
                filter="'Price_range' <= 3",
                return_properties=True,
            )
        )
        print("\nRecomandări user_1 ('Price_range' <= 3):", rec_active.get("recomms", []))

        rec_cold = client.send(
            RecommendItemsToUser(
                "user_cold_start",
                count=5,
                return_properties=True,
            )
        )
        print("\nRecomandări user_cold_start:", rec_cold.get("recomms", []))
    except APIException as e:
        print("Eroare API la recomandări:", e)


if __name__ == "__main__":
    main()