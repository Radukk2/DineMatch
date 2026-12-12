import os
import pandas as pd
from recombee_api_client.api_client import RecombeeClient, Region
from recombee_api_client.api_requests import (
    AddDetailView,
    AddRating,
    RecommendItemsToUser,
    Batch,
)

# 1. Configurare client Recombee (aceleași credențiale ca la pasul anterior)
DB_NAME = 'dinematch-dev'
PRIVATE_TOKEN = 'REDACTED'

# Ajustează regiunea dacă workspace-ul tău este în altă zonă
client = RecombeeClient(DB_NAME, PRIVATE_TOKEN, region=Region.EU_WEST)

# 2. Încarcă dataset-ul tău de restaurante pentru a lua ID-uri reale
df_restaurants = pd.read_csv("restaurants_clean.csv")  # înlocuiește cu calea fișierului tău
restaurant_ids = df_restaurants["Restaurant ID"].astype(str).tolist()

if len(restaurant_ids) < 6:
    raise ValueError("Ai nevoie de cel puțin câteva restaurante în dataset pentru a genera interacțiuni.")

r0, r1, r2, r3, r4, r5 = restaurant_ids[:6]

# 3. Construim lista de interacțiuni (DetailView + Rating între -1.0 și 1.0)
# user_1 și user_2 au gusturi/interacțiuni suprapuse pe r0 pentru a alimenta filtrarea colaborativă
interactions = [
    # user_1
    AddDetailView("user_1", r0, cascade_create=True),
    AddRating("user_1", r0, rating=1.0, cascade_create=True),
    AddDetailView("user_1", r1, cascade_create=True),
    AddRating("user_1", r1, rating=0.8, cascade_create=True),

    # user_2
    AddDetailView("user_2", r0, cascade_create=True),
    AddRating("user_2", r0, rating=0.9, cascade_create=True),
    AddDetailView("user_2", r2, cascade_create=True),
    AddRating("user_2", r2, rating=1.0, cascade_create=True),

    # user_3
    AddDetailView("user_3", r3, cascade_create=True),
    AddRating("user_3", r3, rating=1.0, cascade_create=True),
    AddDetailView("user_3", r4, cascade_create=True),
    AddRating("user_3", r4, rating=0.6, cascade_create=True),

    # user_4
    AddDetailView("user_4", r5, cascade_create=True),
    AddRating("user_4", r5, rating=0.8, cascade_create=True),
]

# user_cold_start rămâne intenționat fără interacțiuni pentru testarea cold start-ului

# 4. Trimitem toate interacțiunile într-un singur Batch
responses = client.send(Batch(interactions))
print(f"Au fost trimise {len(interactions)} comenzi de interacțiune în Recombee.")

# 5. Test rapid: comparăm recomandările pentru user_1 vs user_cold_start
for uid in ["user_1", "user_cold_start"]:
    recs = client.send(
        RecommendItemsForUser(
            uid,
            count=5,
            return_properties=True,
        )
    )
    print(f"\nRecomandări pentru {uid}:")
    for item in recs.get("recomms", []):
        print(f"  - Item ID: {item['id']} | Props: {item.get('values')}")