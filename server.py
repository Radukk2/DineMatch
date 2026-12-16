import os
import re
import shutil
import subprocess
import threading
import webbrowser

from flask import Flask, jsonify, request, send_from_directory

from config import get_client
from content_based import ContentBasedRecommender
from recombee_api_client.api_requests import (
    AddDetailView,
    AddRating,
    AddUser,
    Batch,
    ListUserDetailViews,
    ListUserRatings,
    RecommendItemsToUser,
    SetUserValues,
)
from recombee_api_client.inputs.logic import Logic
from recombee_api_client.exceptions import APIException

# --- Configurare Recombee (cheia vine din .env, vezi config.py) ---
PORT = int(os.getenv("PORT", "5050"))

client = get_client()
cbf = ContentBasedRecommender()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, static_folder=os.path.join(BASE_DIR, "static"), static_url_path="/static")

CITIES = ["New Delhi", "Gurgaon", "Noida", "Makati City", "Mandaluyong City", "Jakarta"]
CUISINES = [
    "Italian", "North Indian", "Chinese", "Japanese", "Pizza",
    "Mediterranean", "Fast Food", "Cafe", "Desserts", "Seafood",
]

# Profilurile demonstrative (aceleași ca în versiunea Streamlit)
USERS = {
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
        "name": "Andrei", "tagline": "Makati City • Gourmet",
        "city": "Makati City", "price": 3, "cuisines": ["Japanese", "Sushi"],
        "booking": True, "delivery": False,
    },
    "user_cold_start": {
        "name": "Cont nou", "tagline": "Cold start • fără istoric",
        "city": "New Delhi", "price": 2, "cuisines": ["Italian"],
        "booking": False, "delivery": False,
    },
}

SCENARIOS = [
    {
        "id": "s1", "title": "Cină cu rezervare", "subtitle": "New Delhi • buget ≤ $$ • rezervare masă",
        "user": "user_1",
        "filters": {"city": "New Delhi", "price": 2, "booking": True, "delivery": False, "cuisine": "Toate"},
    },
    {
        "id": "s2", "title": "Comandă acasă", "subtitle": "Livrare online + istoric colaborativ",
        "user": "user_2",
        "filters": {"city": "New Delhi", "price": 3, "booking": False, "delivery": True, "cuisine": "Toate"},
    },
    {
        "id": "s3", "title": "Utilizator nou", "subtitle": "Cold start + preferințe din chestionar",
        "user": "user_cold_start",
        "filters": {"city": "New Delhi", "price": 2, "booking": False, "delivery": False, "cuisine": "Italian"},
    },
]

CURRENCY_MAP = {
    "Indian Rupees(Rs.)": "INR", "Dollar($)": "USD", "Pounds(£)": "GBP", "Pounds()": "GBP",
    "Brazilian Real(R$)": "BRL", "Emirati Diram(AED)": "AED", "Rand(R)": "ZAR",
    "NewZealand($)": "NZD", "Turkish Lira(TL)": "TRY", "Botswana Pula(P)": "BWP",
    "Indonesian Rupiah(IDR)": "IDR", "Qatari Rial(QR)": "QAR", "Sri Lankan Rupee(LKR)": "LKR",
}


def currency_abbr(raw):
    if not raw:
        return ""
    val = str(raw).strip()
    if val in CURRENCY_MAP:
        return CURRENCY_MAP[val]
    m = re.search(r"\(([^)]+)\)", val)
    return m.group(1).strip() if m else val[:4].upper()


def as_list(value):
    """Normalizează Cuisines la listă de string-uri (Recombee poate returna set, string sau null)."""
    if value is None:
        return []
    if isinstance(value, str):
        return [c.strip() for c in value.split(",") if c.strip()]
    if isinstance(value, (list, tuple, set)):
        return [str(c).strip() for c in value if str(c).strip()]
    return [str(value)]


def as_number(value, cast=float):
    try:
        return cast(value)
    except (TypeError, ValueError):
        return cast(0)


def build_reql(f):
    """Construiește filtrul ReQL din filtrele contextuale."""
    conditions = [f"'Price_range' <= {int(f.get('price', 4))}"]
    city = f.get("city")
    if city and city != "Toate orașele":
        conditions.append(f"'City' == \"{city}\"")
    cuisine = f.get("cuisine")
    if cuisine and cuisine != "Toate":
        conditions.append(f'"{cuisine}" in \'Cuisines\'')
    if f.get("booking"):
        conditions.append("'Has_Table_booking' == true")
    if f.get("delivery"):
        conditions.append("'Has_Online_delivery' == true")
    return " and ".join(conditions)


def api_error(e, status=502):
    return jsonify({"error": str(e)}), status


# --- Rute ---

@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/meta")
def meta():
    return jsonify({"cities": CITIES, "cuisines": CUISINES, "scenarios": SCENARIOS, "users": USERS})


@app.post("/api/users")
def create_user():
    data = request.get_json(force=True) or {}
    name = str(data.get("name", "")).strip()
    clean_id = re.sub(r"[^a-zA-Z0-9_\-]", "_", name.lower())
    if not clean_id:
        return jsonify({"error": "Introdu un nume valid."}), 400
    city = data.get("city") or CITIES[0]
    price = int(data.get("price") or 2)
    cuisines = [c for c in (data.get("cuisines") or []) if isinstance(c, str)]
    try:
        client.send(Batch([
            AddUser(clean_id),
            SetUserValues(
                clean_id,
                {"city": city, "preferred_price_range": price, "preferred_cuisines": cuisines},
                cascade_create=True,
            ),
        ]))
    except APIException as e:
        return api_error(e)
    USERS[clean_id] = {
        "name": name, "tagline": f"{city} • cont nou",
        "city": city, "price": price, "cuisines": cuisines,
        "booking": False, "delivery": False,
    }
    return jsonify({"id": clean_id, "user": USERS[clean_id]})


# --- Sistem hibrid ---------------------------------------------------------
#
# Componenta colaborativă (CF): Recombee, logic `recombee:personal`, învățată din
#   interacțiunile utilizatorilor (vizualizări + aprecieri).
# Componenta content-based (CBF): content_based.py, pe atributele restaurantelor
#   și profilul utilizatorului (chestionar + restaurante apreciate).
# Combinare: hibrid ponderat  score = α·CF + (1-α)·CBF, unde α crește cu numărul
#   de interacțiuni ale utilizatorului. Fără istoric (cold start) α = 0, adică
#   sistemul trece automat pe content-based (hibrid de tip „switching”).

CF_CANDIDATES = 40
MODES = ("hybrid", "cf", "cbf")


def alpha_for(n_interactions: int) -> float:
    if n_interactions <= 0:
        return 0.0
    return round(min(0.6, 0.2 + 0.1 * n_interactions), 2)


def item_payload(item_id, recombee_values=None):
    """Proprietățile unui restaurant: din Dataset.csv, cu fallback pe Recombee."""
    local = cbf.items.get(item_id)
    if local:
        return {
            "id": item_id, "name": local["name"], "city": local["city"],
            "locality": local["locality"], "address": local["address"],
            "cuisines": local["cuisines"], "price_range": local["price_range"],
            "avg_cost": local["avg_cost"], "currency": currency_abbr(local["currency_raw"]),
            "rating": local["rating"], "votes": local["votes"],
            "booking": local["booking"], "delivery": local["delivery"],
        }
    p = recombee_values or {}
    return {
        "id": item_id,
        "name": p.get("Restaurant_Name") or f"Restaurant #{item_id}",
        "city": p.get("City") or "", "locality": p.get("Locality") or "",
        "address": p.get("Address") or "", "cuisines": as_list(p.get("Cuisines")),
        "price_range": as_number(p.get("Price_range"), int),
        "avg_cost": as_number(p.get("Average_Cost_for_two"), int),
        "currency": currency_abbr(p.get("Currency")),
        "rating": as_number(p.get("Aggregate_rating"), float),
        "votes": as_number(p.get("Votes"), int),
        "booking": bool(p.get("Has_Table_booking")),
        "delivery": bool(p.get("Has_Online_delivery")),
    }


def _batch_json(resp, idx, default):
    try:
        r = resp[idx]
        return r.get("json", default) if r.get("code") in (200, 201) else default
    except (IndexError, AttributeError, TypeError):
        return default


@app.post("/api/recommend")
def recommend():
    data = request.get_json(force=True) or {}
    user = data.get("user") or "user_1"
    filters = data.get("filters") or {}
    count = max(1, min(int(data.get("count", 9)), 30))
    discovery = bool(data.get("discovery"))
    mode = data.get("mode") if data.get("mode") in MODES else "hybrid"
    reql = build_reql(filters)

    # Modul "descoperire" scoate la suprafață restaurantele din long tail:
    # în Recombee prin diversity + rotation, în CBF prin scorul de noutate.
    extra = {"diversity": 0.7, "rotation_rate": 0.8, "rotation_time": 3600} if discovery else {}

    # 1) Un singur apel Batch: recomandări CF + istoricul utilizatorului
    try:
        resp = client.send(Batch([
            RecommendItemsToUser(
                user, CF_CANDIDATES if mode == "hybrid" else count,
                filter=reql, return_properties=True, cascade_create=True,
                logic=Logic(name="recombee:personal"), **extra,
            ),
            ListUserRatings(user),
            ListUserDetailViews(user),
        ]))
    except APIException as e:
        return api_error(e)

    cf_resp = _batch_json(resp, 0, {})
    ratings = _batch_json(resp, 1, []) or []
    views = _batch_json(resp, 2, []) or []
    recomm_id = cf_resp.get("recommId")
    cf_list = cf_resp.get("recomms", [])

    liked = {}
    for r in ratings:
        liked[str(r.get("itemId"))] = max(liked.get(str(r.get("itemId")), -1.0), float(r.get("rating", 0)))
    n_interactions = len(ratings) + len(views)
    alpha = {"hybrid": alpha_for(n_interactions), "cf": 1.0, "cbf": 0.0}[mode]

    # 2) Profil content-based
    prof_src = USERS.get(user, {})
    profile = cbf.build_profile(prof_src.get("cuisines", []), liked)
    pref_price = prof_src.get("price") or filters.get("price") or 2

    # 3) Scoruri
    cf_scores, cf_values = {}, {}
    n_cf = len(cf_list)
    for rank, it in enumerate(cf_list):
        cf_scores[it["id"]] = 1.0 - rank / max(n_cf, 1)   # scor din poziție, în [0, 1]
        cf_values[it["id"]] = it.get("values") or {}

    candidates = set(cf_scores)
    if mode != "cf":
        exclude = {i for i, r in liked.items() if r > 0}
        for _, it in cbf.recommend(profile, pref_price, filters, CF_CANDIDATES, exclude, discovery):
            candidates.add(it["id"])

    cbf_raw = {}
    for item_id in candidates:
        local = cbf.items.get(item_id)
        cbf_raw[item_id] = cbf.score_item(local, profile, pref_price, discovery) if local else 0.0
    max_cbf = max(cbf_raw.values(), default=0) or 1.0

    rows = []
    for item_id in candidates:
        cf_s = cf_scores.get(item_id, 0.0)
        cbf_s = cbf_raw[item_id] / max_cbf
        final = alpha * cf_s + (1 - alpha) * cbf_s
        rows.append((final, cf_s, cbf_s, item_id))

    if mode == "cf":
        rows.sort(key=lambda r: -r[1])
    else:
        rows.sort(key=lambda r: -r[0])

    items = []
    for final, cf_s, cbf_s, item_id in rows[:count]:
        payload = item_payload(item_id, cf_values.get(item_id))
        local = cbf.items.get(item_id)
        matched = cbf.explain(local, profile) if local else []
        in_cf = item_id in cf_scores
        source = "both" if in_cf and cbf_s >= 0.5 and alpha < 1 else ("cf" if in_cf else "cbf")
        if mode == "cf":
            source = "cf"
        reasons = []
        if matched and mode != "cf":
            reasons.append("Se potrivește cu gusturile tale: " + ", ".join(matched))
        if in_cf and alpha > 0:
            reasons.append("Utilizatori cu gusturi asemănătoare l-au apreciat")
        if not reasons:
            reasons.append("Popular și bine cotat în zona aleasă")
        payload.update({
            "recommId": recomm_id if in_cf else None,
            "source": source,
            "scores": {"cf": round(cf_s, 3), "cbf": round(cbf_s, 3), "hybrid": round(final, 3)},
            "reasons": reasons,
        })
        items.append(payload)

    return jsonify({
        "recommId": recomm_id, "reql": reql, "discovery": discovery,
        "mode": mode, "alpha": alpha, "interactions": n_interactions,
        "cfCount": n_cf, "items": items,
    })


def _interaction(kind):
    data = request.get_json(force=True) or {}
    user, item, recomm_id = data.get("user"), data.get("item"), data.get("recommId")
    if not user or not item:
        return jsonify({"error": "Lipsește user sau item."}), 400
    try:
        # recommId se trimite doar pentru itemii veniți din Recombee
        extra = {"recomm_id": recomm_id} if recomm_id else {}
        if kind == "view":
            client.send(AddDetailView(user, item, cascade_create=True, **extra))
        else:
            client.send(AddRating(user, item, 1.0, cascade_create=True, **extra))
    except APIException as e:
        return api_error(e)
    return jsonify({"ok": True})


@app.post("/api/view")
def view():
    return _interaction("view")


@app.post("/api/like")
def like():
    return _interaction("like")


def is_wsl():
    try:
        with open("/proc/version", encoding="utf-8") as f:
            return "microsoft" in f.read().lower()
    except OSError:
        return False


def open_browser(url):
    """Deschide browserul; în WSL folosește browserul din Windows."""
    if is_wsl():
        for cmd in (["wslview", url], ["cmd.exe", "/c", "start", "", url], ["explorer.exe", url]):
            if shutil.which(cmd[0]):
                try:
                    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd="/")
                    return
                except OSError:
                    continue
        return
    webbrowser.open(url)


if __name__ == "__main__":
    url = f"http://localhost:{PORT}"
    # În WSL2 ascultăm pe toate interfețele ca serverul să fie accesibil din Windows.
    host = os.getenv("HOST", "0.0.0.0" if is_wsl() else "127.0.0.1")
    print(f"\n  DineMatch rulează la {url}  (Ctrl+C pentru oprire)\n")
    if os.getenv("NO_BROWSER") != "1":
        threading.Timer(1.0, lambda: open_browser(url)).start()
    app.run(host=host, port=PORT, debug=False)
