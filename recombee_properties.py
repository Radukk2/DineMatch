import pandas as pd
from config import RECOMBEE_DB_ID as DB_NAME, get_client
from recombee_api_client.api_requests import AddItemProperty, ListItemProperties
from recombee_api_client.exceptions import APIException

# TODO 1: Configurare credentiale Recombee
# Cheia se citeste din .env (vezi config.py si .env.example)

# Initializarea clientului Recombee
client = get_client()

# TODO 2: Configurare dataset propriu
PATH_DATASET = 'Dataset.csv'

# TODO 3: Definirea schemei de date (nume fara spatii pentru a evita erorile de semnatura HMAC)
# Fiecare intrare mapeaza coloana originala din CSV ("csv_col") la numele proprietatii din Recombee ("name")
PROPRIETATI_CATALOG = [
    {"csv_col": "Restaurant Name", "name": "Restaurant_Name", "type": "string"},
    {"csv_col": "City", "name": "City", "type": "string"},
    {"csv_col": "Address", "name": "Address", "type": "string"},
    {"csv_col": "Locality", "name": "Locality", "type": "string"},
    {"csv_col": "Cuisines", "name": "Cuisines", "type": "set"},
    {"csv_col": "Average Cost for two", "name": "Average_Cost_for_two", "type": "int"},
    {"csv_col": "Currency", "name": "Currency", "type": "string"},
    {"csv_col": "Price range", "name": "Price_range", "type": "int"},
    {"csv_col": "Aggregate rating", "name": "Aggregate_rating", "type": "double"},
    {"csv_col": "Votes", "name": "Votes", "type": "int"},
    {"csv_col": "Has Table booking", "name": "Has_Table_booking", "type": "boolean"},
    {"csv_col": "Has Online delivery", "name": "Has_Online_delivery", "type": "boolean"},
    {"csv_col": "Country Code", "name": "Country_Code", "type": "int"},
]


def load_dataset():
    """Functie helper care citeste si verifica dataset-ul"""
    try:
        df = pd.read_csv(PATH_DATASET)
        total_randuri = len(df)
        print(f"Dataset incarcat cu succes! Total randuri: {total_randuri}")

        if total_randuri < 100:
            print("ATENTIE: Dataset-ul are sub 100 de produse!")
        elif total_randuri > 10 * 1000:
            print("ATENTIE: Dataset-ul este prea mare! Limitati-l la primele 10K randuri.")

        # Verificam daca toate coloanele din schema exista in CSV
        coloane_lipsa = [
            p["csv_col"] for p in PROPRIETATI_CATALOG if p["csv_col"] not in df.columns
        ]
        if coloane_lipsa:
            print(f"ATENTIE: Urmatoarele coloane nu exista in CSV: {coloane_lipsa}")

        print("\nPreview primele 3 randuri:")
        print(df.head(3))
        print("-" * 50)
        return df
    except FileNotFoundError:
        print(f"Eroare: Fisierul '{PATH_DATASET}' nu a fost gasit!")
        return None


def set_properties():
    """Functie care trimite structura coloanelor catre Recombee"""
    print(f"\nIncepe definirea proprietatilor pentru baza de date: '{DB_NAME}'...")

    for prop in PROPRIETATI_CATALOG:
        prop_name = prop["name"].strip().replace(" ", "_")

        try:
            client.send(AddItemProperty(prop_name, prop["type"]))
            print(f"Proprietatea '{prop_name}' ({prop['type']}) a fost adaugata cu succes.")
        except APIException as e:
            if "already exists" in str(e).lower():
                print(f"Proprietatea '{prop_name}' exista deja in Recombee.")
            else:
                print(f"Eroare API la proprietatea '{prop_name}': {e}")


def verify():
    """Interogheaza API-ul pentru a lista toate proprietatile active din cont"""
    print("\nSe verifica structura finala din Recombee Admin UI...")
    try:
        atribute_active = client.send(ListItemProperties())
        print("Proprietatile configurate in acest moment in baza ta de date:")
        for atribute in atribute_active:
            print(f"- {atribute['name']} => tip de date: {atribute['type']}")
    except APIException as e:
        print(f"Nu s-a putut efectua verificarea. Detalii eroare: {e}")


if __name__ == "__main__":
    dataset_ok = load_dataset()

    if dataset_ok is not None:
        set_properties()
        verify()