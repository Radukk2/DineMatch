"""
Componenta content-based (CBF) a sistemului hibrid DineMatch.

Rulează local, pe Dataset.csv, independent de Recombee:
  * fiecare restaurant e descris de un vector TF-IDF peste bucătării
    (bucătăriile rare cântăresc mai mult decât cele foarte comune);
  * profilul utilizatorului = bucătăriile preferate din chestionar
    + bucătăriile restaurantelor pe care le-a apreciat (rating > 0);
  * scorul combină similaritatea cosinus cu profilul, potrivirea de buget
    și calitatea (rating bayesian + numărul de voturi) — sau noutatea,
    în modul descoperire.
"""

import math
import os
import re
from collections import Counter

import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATASET_PATH = os.path.join(BASE_DIR, "Dataset.csv")

# Ponderi pentru scorul content-based
W_SIMILARITY = 0.60
W_PRICE = 0.10
W_QUALITY = 0.30
PRIOR_VOTES = 50  # m din formula ratingului bayesian


def normalize_item_id(raw_id) -> str:
    """Același ID ca la încărcarea în Recombee (recombee_items.py)."""
    return re.sub(r"[^a-zA-Z0-9_\-:@\.\$]", "_", str(raw_id).strip())


def _parse_cuisines(value):
    raw = str(value).strip()
    if not raw or raw.lower() in ("unknown", "nan"):
        return []
    return [c.strip() for c in raw.split(",") if c.strip()]


def _yes(value) -> bool:
    return str(value).strip().lower() == "yes"


class ContentBasedRecommender:
    def __init__(self, path: str = DATASET_PATH):
        df = pd.read_csv(path).drop_duplicates(subset=["Restaurant ID"])
        self.items = {}
        for _, r in df.iterrows():
            item_id = normalize_item_id(r["Restaurant ID"])
            self.items[item_id] = {
                "id": item_id,
                "name": str(r["Restaurant Name"]).strip(),
                "city": str(r["City"]).strip(),
                "locality": str(r["Locality"]).strip() if pd.notna(r["Locality"]) else "",
                "address": str(r["Address"]).strip() if pd.notna(r["Address"]) else "",
                "cuisines": _parse_cuisines(r["Cuisines"]),
                "price_range": int(r["Price range"]) if pd.notna(r["Price range"]) else 0,
                "avg_cost": int(r["Average Cost for two"]) if pd.notna(r["Average Cost for two"]) else 0,
                "currency_raw": str(r["Currency"]).strip(),
                "rating": float(r["Aggregate rating"]) if pd.notna(r["Aggregate rating"]) else 0.0,
                "votes": int(r["Votes"]) if pd.notna(r["Votes"]) else 0,
                "booking": _yes(r["Has Table booking"]),
                "delivery": _yes(r["Has Online delivery"]),
            }

        # IDF pe bucătării
        n = len(self.items)
        df_counts = Counter(c for it in self.items.values() for c in set(it["cuisines"]))
        self.idf = {c: math.log(n / cnt) + 1.0 for c, cnt in df_counts.items()}

        # Vectori TF-IDF normalizați L2
        for it in self.items.values():
            it["vec"] = self._normalize({c: self.idf.get(c, 1.0) for c in it["cuisines"]})

        # Rating bayesian: (v*R + m*C) / (v + m), C = media ratingurilor evaluate
        rated = [it["rating"] for it in self.items.values() if it["rating"] > 0]
        mean_rating = sum(rated) / len(rated) if rated else 3.0
        max_log_votes = max(math.log1p(it["votes"]) for it in self.items.values()) or 1.0
        for it in self.items.values():
            v, r = it["votes"], it["rating"]
            # Rating 0 înseamnă „Not rated” (nu nota 0): ignorăm voturile în medie
            v_rated = v if r > 0 else 0
            bayes = ((v_rated * r + PRIOR_VOTES * mean_rating) / (v_rated + PRIOR_VOTES)) / 5.0
            confidence = math.log1p(v) / max_log_votes  # cât de cunoscut e restaurantul
            # Calitate = rating bayesian + încredere (un 4.0 din 3000 de voturi > un 4.0 din 2)
            it["quality"] = 0.5 * bayes + 0.5 * confidence
            # Noutate (long tail): restaurantele cu puține voturi primesc scor mare
            it["novelty"] = 1.0 - confidence

    # ---------- utilitare ----------
    @staticmethod
    def _normalize(vec):
        norm = math.sqrt(sum(w * w for w in vec.values()))
        return {k: w / norm for k, w in vec.items()} if norm else {}

    @staticmethod
    def _cosine(a, b):
        if len(a) > len(b):
            a, b = b, a
        return sum(w * b.get(k, 0.0) for k, w in a.items())

    @staticmethod
    def matches_filters(it, f) -> bool:
        if it["price_range"] > int(f.get("price", 4)):
            return False
        city = f.get("city")
        if city and city != "Toate orașele" and it["city"] != city:
            return False
        cuisine = f.get("cuisine")
        if cuisine and cuisine != "Toate" and cuisine not in it["cuisines"]:
            return False
        if f.get("booking") and not it["booking"]:
            return False
        if f.get("delivery") and not it["delivery"]:
            return False
        return True

    # ---------- profil și scor ----------
    def build_profile(self, preferred_cuisines, liked):
        """
        preferred_cuisines: lista din chestionar.
        liked: dict {item_id: rating} — interacțiunile pozitive ale utilizatorului.
        """
        profile = Counter()
        for c in preferred_cuisines or []:
            profile[c] += self.idf.get(c, 1.0)
        for item_id, rating in (liked or {}).items():
            it = self.items.get(item_id)
            if it and rating > 0:
                for c, w in it["vec"].items():
                    profile[c] += w * rating
        return self._normalize(dict(profile))

    def score_item(self, it, profile, preferred_price, discovery=False):
        sim = self._cosine(profile, it["vec"]) if profile else 0.0
        price_fit = 1.0 - abs(it["price_range"] - preferred_price) / 3.0 if preferred_price else 0.5
        third = it["novelty"] if discovery else it["quality"]
        return W_SIMILARITY * sim + W_PRICE * price_fit + W_QUALITY * third

    def explain(self, it, profile):
        matched = [c for c in it["cuisines"] if c in profile]
        matched.sort(key=lambda c: -profile[c])
        return matched[:3]

    def recommend(self, profile, preferred_price, filters, count, exclude=(), discovery=False):
        scored = []
        for it in self.items.values():
            if it["id"] in exclude or not self.matches_filters(it, filters):
                continue
            scored.append((self.score_item(it, profile, preferred_price, discovery), it))
        scored.sort(key=lambda x: -x[0])
        return scored[:count]
