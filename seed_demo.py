"""
Populează (sau resetează) utilizatorii și interacțiunile demonstrative în Recombee.

Rulare (după recombee_properties.py și recombee_items.py):
    python3 seed_demo.py

Ce face:
  1. definește proprietățile utilizatorilor (name, city, preferred_price_range,
     preferred_cuisines);
  2. șterge și recreează utilizatorii de prezentare (user_1, user_2, user_3,
     user_evolution, user_cold_start) și utilizatorii sintetici sim_*,
     împreună cu tot istoricul lor;
  3. trimite interacțiunile (DetailView + Rating) generate în demo_data.py.

Se poate rula de câte ori vrei: rezultatul e mereu același. Recomandat înainte
de prezentare, ca aprecierile din repetiții să nu influențeze demo-ul.
"""

from recombee_api_client.api_requests import AddUserProperty, Batch
from recombee_api_client.exceptions import APIException

import demo_data
from config import RECOMBEE_DB_ID, get_client
from content_based import ContentBasedRecommender

USER_PROPERTIES = [
    ("name", "string"),
    ("city", "string"),
    ("preferred_price_range", "int"),
    ("preferred_cuisines", "set"),
]


def ensure_user_properties(client):
    for name, kind in USER_PROPERTIES:
        try:
            client.send(AddUserProperty(name, kind))
            print(f"  + proprietate utilizator '{name}' ({kind})")
        except APIException as e:
            if "already exists" not in str(e).lower() and "409" not in str(e):
                raise


def send(client, requests):
    """Trimite cererile în loturi și numără erorile (ignorăm 404 la DeleteUser)."""
    errors = 0
    for i in range(0, len(requests), 500):
        responses = client.send(Batch(requests[i:i + 500]))
        for req, r in zip(requests[i:i + 500], responses):
            if r.get("code") in (200, 201):
                continue
            if type(req).__name__ == "DeleteUser" and r.get("code") == 404:
                continue
            errors += 1
            if errors <= 3:
                print("  ! eroare:", type(req).__name__, r)
    return errors


def main():
    client = get_client()
    items = ContentBasedRecommender().items
    users = demo_data.all_seed_users(items)

    print(f"Baza de date: {RECOMBEE_DB_ID}")
    print("1. Proprietăți utilizatori")
    ensure_user_properties(client)

    print(f"2. Recreez {len(users)} utilizatori "
          f"({len(demo_data.DEMO_USERS)} de prezentare + {len(users) - len(demo_data.DEMO_USERS)} sintetici)")
    requests = []
    for user_id, data in users.items():
        requests += demo_data.user_requests(user_id, data)
    n_inter = sum(len(d["interactions"]) for d in users.values())
    errors = send(client, requests)
    print(f"3. Trimise {n_inter} interacțiuni ({2 * n_inter} cereri DetailView + Rating), erori: {errors}")

    print("\nIstoricul utilizatorilor de prezentare:")
    for uid in demo_data.DEMO_USERS:
        names = [f"{items[i]['name']} ({r:+.1f})" for i, r in users[uid]["interactions"]]
        print(f"  {uid:16} {', '.join(names) if names else '— fără istoric (cold start)'}")


if __name__ == "__main__":
    main()
