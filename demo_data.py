"""
Date demonstrative DineMatch: utilizatorii de prezentare + utilizatori sintetici.

Tot ce se generează aici e determinist (seed fix), deci `seed_demo.py` și
butonul „Resetează istoricul” din interfață produc mereu exact aceleași date.

Ideea: filtrarea colaborativă are nevoie de mulți utilizatori cu gusturi
coerente. Creăm câteva „grupuri de gust” în New Delhi (italian, north indian,
cafenele, chinezesc), după bucătăria principală a restaurantului. Membrii unui grup apreciază
aceleași câteva restaurante populare („hub”-uri) plus restaurante diferite,
mai puțin cunoscute, din același stil. Astfel:
  * cine apreciază un hub ajunge „vecin” cu grupul → CF îi recomandă
    restaurantele apreciate de ceilalți membri;
  * restaurantele mai puțin cunoscute primesc și ele interacțiuni (long tail).
"""

import random

SEED = 42

# Grupuri de gust pentru utilizatorii sintetici
CLUSTERS = {
    "italian": {"city": "New Delhi", "cuisines": ["Italian", "Pizza"], "price": 2, "size": 8},
    "north_indian": {"city": "New Delhi", "cuisines": ["North Indian", "Mughlai"], "price": 2, "size": 8},
    "cafe": {"city": "New Delhi", "cuisines": ["Cafe", "Desserts", "Bakery"], "price": 2, "size": 6},
    "chinese": {"city": "New Delhi", "cuisines": ["Chinese", "Thai"], "price": 2, "size": 6},
}

HUBS = 5        # restaurante populare comune într-un grup
POOL = 30       # câte restaurante intră în „stilul” unui grup

# Utilizatorii folosiți în prezentare (apar în meniul din interfață)
DEMO_USERS = {
    "user_1": {
        "name": "Alex", "tagline": "New Delhi • Cină & rezervări",
        "city": "New Delhi", "price": 2, "cuisines": ["Italian", "Mediterranean"],
        "booking": True, "delivery": False,
    },
    "user_2": {
        "name": "Maria", "tagline": "New Delhi • Comandă acasă",
        "city": "New Delhi", "price": 2, "cuisines": ["Italian", "Pizza"],
        "booking": False, "delivery": True,
    },
    "user_3": {
        "name": "Andrei", "tagline": "New Delhi • Chinezesc & thai",
        "city": "New Delhi", "price": 2, "cuisines": ["Chinese", "Thai"],
        "booking": False, "delivery": False,
    },
    "user_evolution": {
        "name": "Ioana", "tagline": "New Delhi • Evoluția recomandărilor",
        "city": "New Delhi", "price": 3, "cuisines": ["North Indian"],
        "booking": False, "delivery": False,
    },
    "user_cold_start": {
        "name": "Cont nou", "tagline": "Cold start • fără istoric",
        "city": "New Delhi", "price": 2, "cuisines": ["Italian"],
        "booking": False, "delivery": False,
    },
}


def _pool(items, city, cuisines, max_price, min_votes=10):
    """Restaurantele dintr-un stil (după bucătăria principală), sortate după popularitate."""
    out = [
        it for it in items.values()
        if it["city"] == city and it["price_range"] <= max_price
        and it["votes"] >= min_votes and it["cuisines"] and it["cuisines"][0] in cuisines
    ]
    out.sort(key=lambda it: (-it["votes"], it["id"]))
    return out[:POOL]


def cluster_pools(items):
    return {name: _pool(items, c["city"], c["cuisines"], c["price"]) for name, c in CLUSTERS.items()}


def synthetic_users(items):
    """
    Returnează {user_id: {"profile": {...}, "interactions": [(item_id, rating), ...]}}.
    rating ∈ [-1, 1]; fiecare interacțiune = DetailView + Rating.
    """
    rnd = random.Random(SEED)
    pools = cluster_pools(items)
    users = {}
    for name, c in CLUSTERS.items():
        pool = pools[name]
        if len(pool) < HUBS + 5:
            continue
        hubs, rest = pool[:HUBS], pool[HUBS:]
        other_hubs = [p[0] for n, p in pools.items() if n != name and p]
        for i in range(1, c["size"] + 1):
            inter = [(it["id"], round(rnd.uniform(0.8, 1.0), 2)) for it in rnd.sample(hubs, 3)]
            inter += [(it["id"], round(rnd.uniform(0.5, 1.0), 2)) for it in rnd.sample(rest, min(5, len(rest)))]
            # un restaurant popular dintr-un alt stil, evaluat negativ
            liked_ids = {i for i, _ in inter}
            candidates = [h for h in other_hubs if h["id"] not in liked_ids]
            if candidates:
                inter.append((rnd.choice(candidates)["id"], -0.6))
            users[f"sim_{name}_{i:02d}"] = {
                "profile": {"name": f"Sim {name} {i}", "city": c["city"], "price": c["price"],
                            "cuisines": c["cuisines"]},
                "interactions": inter,
            }
    return users


def demo_interactions(items, user_id):
    """Istoricul inițial al utilizatorilor de prezentare."""
    pools = cluster_pools(items)
    ital, north, chinese = pools["italian"], pools["north_indian"], pools["chinese"]

    def first(pool, n, pred=lambda it: True):
        return [it for it in pool if pred(it)][:n]

    if user_id == "user_1":
        # Alex: italian, cu rezervare — 3 hub-uri din grupul italian
        picks = first(ital[:HUBS * 2], 3, lambda it: it["booking"]) or ital[:3]
        return [(it["id"], 1.0) for it in picks]
    if user_id == "user_2":
        # Maria: italian/pizza cu livrare + un north indian
        picks = first(ital[:HUBS * 2], 2, lambda it: it["delivery"]) or ital[:2]
        extra = [(north[0]["id"], 0.7)] if north else []
        return [(it["id"], 1.0) for it in picks] + extra
    if user_id == "user_3":
        # Andrei: 3 hub-uri din grupul chinezesc
        return [(it["id"], 1.0) for it in chinese[:3]]
    # user_evolution și user_cold_start pornesc fără istoric
    return []


def all_seed_users(items):
    """Toți utilizatorii (prezentare + sintetici) cu profil și interacțiuni."""
    users = {
        uid: {"profile": {k: p[k] for k in ("name", "city", "price", "cuisines")},
              "interactions": demo_interactions(items, uid)}
        for uid, p in DEMO_USERS.items()
    }
    users.update(synthetic_users(items))
    return users


def user_requests(user_id, data, with_delete=True):
    """Cererile Recombee care (re)creează un utilizator cu istoricul lui."""
    from recombee_api_client.api_requests import (
        AddDetailView, AddRating, AddUser, DeleteUser, SetUserValues,
    )
    p = data["profile"]
    reqs = [DeleteUser(user_id)] if with_delete else []
    reqs += [
        AddUser(user_id),
        SetUserValues(user_id, {
            "name": p["name"], "city": p["city"],
            "preferred_price_range": p["price"], "preferred_cuisines": p["cuisines"],
        }, cascade_create=True),
    ]
    for item_id, rating in data["interactions"]:
        reqs.append(AddDetailView(user_id, item_id, cascade_create=True))
        reqs.append(AddRating(user_id, item_id, rating, cascade_create=True))
    return reqs
