import re
import pandas as pd
from recombee_api_client.api_client import RecombeeClient, Region
from recombee_api_client.api_requests import Batch, SetItemValues
from recombee_api_client.exceptions import APIException

# TODO 1: Configurare credentiale Recombee
DB_NAME = 'dinematch-dev'
PRIVATE_TOKEN = 'REDACTED'

client = RecombeeClient(DB_NAME, PRIVATE_TOKEN, region=Region.EU_WEST)

# TODO 2: Incarcarea dataset-ului
PATH_DATASET = 'Dataset.csv'


def parse_bool(value):
    """Converteste 'Yes'/'No' in boolean Python."""
    return str(value).strip().lower() == 'yes'


def parse_cuisines(value):
    """Converteste string-ul 'Italian, Pizza' intr-o lista ['Italian', 'Pizza'] pentru tipul 'set'."""
    raw = str(value).strip()
    if not raw or raw.lower() == 'unknown':
        return []
    return [c.strip() for c in raw.split(',') if c.strip()]


def send_batch_with_check(requests_batch, batch_num):
    """Trimite un batch si verifica daca toate sub-request-urile au reusit."""
    try:
        responses = client.send(Batch(requests_batch))
        errors = [r for r in responses if r.get('code') not in (200, 201)]
        if errors:
            print(f"ATENTIE la lotul {batch_num}: {len(errors)} erori. Prima eroare: {errors[0]}")
        else:
            print(f"Lotul {batch_num} ({len(requests_batch)} item-uri) trimis cu succes.")
    except APIException as e:
        print(f"Eroare API la trimiterea lotului {batch_num}: {e}")


def send_items():
    """Functie care citeste dataset-ul si trimite item-urile in Recombee"""
    try:
        df = pd.read_csv(PATH_DATASET)
    except FileNotFoundError:
        print(f"Eroare: Fisierul '{PATH_DATASET}' nu a fost gasit!")
        return

    # Eliminam eventuale duplicate dupa Restaurant ID
    df = df.drop_duplicates(subset=['Restaurant ID'])

    # Umplem valorile lipsa (NaN) pentru coloanele folosite
    df = df.fillna({
        'Restaurant Name': 'Unknown',
        'City': 'Unknown',
        'Locality': 'Unknown',
        'Cuisines': 'Unknown',
        'Average Cost for two': 0,
        'Currency': 'Unknown',
        'Price range': 0,
        'Aggregate rating': 0.0,
        'Votes': 0,
        'Has Table booking': 'No',
        'Has Online delivery': 'No',
    })

    print(f"Se trimit {len(df)} restaurante in Recombee...")

    requests = []
    batch_num = 1

    for _, row in df.iterrows():
        # ID unic bazat pe Restaurant ID (curatat conform regulilor Recombee)
        raw_id = str(row['Restaurant ID']).strip()
        item_id = re.sub(r'[^a-zA-Z0-9_\-:@\.\$]', '_', raw_id)

        # Maparea proprietatilor cu numele definite in Recombee (fara spatii)
        properties = {
            "Restaurant_Name": str(row['Restaurant Name']).strip(),
            "City": str(row['City']).strip(),
            "Locality": str(row['Locality']).strip(),
            # Daca ai definit 'Cuisines' ca tip 'set', foloseste parse_cuisines(...).
            # Daca a ramas tip 'string' din rularea anterioara, inlocuieste linia de mai jos cu:
            # "Cuisines": str(row['Cuisines']).strip(),
            "Cuisines": parse_cuisines(row['Cuisines']),
            "Average_Cost_for_two": int(row['Average Cost for two']),
            "Currency": str(row['Currency']).strip(),
            "Price_range": int(row['Price range']),
            "Aggregate_rating": float(row['Aggregate rating']),
            "Votes": int(row['Votes']),
            "Has_Table_booking": parse_bool(row['Has Table booking']),
            "Has_Online_delivery": parse_bool(row['Has Online delivery']),
        }

        requests.append(SetItemValues(item_id, properties, cascade_create=True))

        # Trimitem in loturi (batch) de cate 100 pentru eficienta
        if len(requests) == 100:
            send_batch_with_check(requests, batch_num)
            requests = []
            batch_num += 1

    # Trimitem si restul ramase
    if requests:
        send_batch_with_check(requests, batch_num)

    print("Procesul de incarcare a item-urilor s-a incheiat!")


if __name__ == "__main__":
    send_items()