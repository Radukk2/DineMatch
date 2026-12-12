import os
import re
import streamlit as st
from recombee_api_client.api_client import RecombeeClient, Region
from recombee_api_client.api_requests import (
    AddDetailView,
    AddRating,
    AddUser,
    Batch,
    GetUserValues,
    RecommendItemsToUser,
    SetUserValues,
)
from recombee_api_client.exceptions import APIException

# --- Configurare Recombee ---
DB_NAME = os.getenv("RECOMBEE_DB_ID", "dinematch-dev")
PRIVATE_TOKEN = os.getenv(
    "RECOMBEE_PRIVATE_TOKEN",
    "REDACTED",
)

st.set_page_config(
    page_title="DineMatch • Descoperire Culinară",
    page_icon="🍽️",
    layout="wide",
    initial_sidebar_state="collapsed",
)


@st.cache_resource
def get_client() -> RecombeeClient:
    return RecombeeClient(DB_NAME, PRIVATE_TOKEN, region=Region.EU_WEST)


client = get_client()

# --- Stilizare CSS pentru aspect de aplicație web clasică ---
st.markdown(
    """
    <style>
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2rem;
            max-width: 1200px;
        }
        .navbar-box {
            background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
            color: white;
            padding: 1.25rem 1.75rem;
            border-radius: 14px;
            margin-bottom: 1.25rem;
        }
        .navbar-title {
            font-size: 1.75rem;
            font-weight: 700;
            margin: 0;
            letter-spacing: -0.5px;
        }
        .navbar-sub {
            font-size: 0.95rem;
            color: #cbd5e1;
            margin-top: 0.25rem;
        }
        .badge {
            display: inline-block;
            padding: 0.2rem 0.6rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            margin-right: 0.35rem;
            margin-bottom: 0.25rem;
        }
        .badge-blue { background-color: #dbeafe; color: #1e40af; }
        .badge-green { background-color: #dcfce7; color: #166534; }
        .badge-amber { background-color: #fef3c7; color: #92400e; }
        .badge-gray { background-color: #f1f5f9; color: #334155; }
        .rating-pill {
            background-color: #15803d;
            color: white;
            font-weight: 700;
            padding: 0.25rem 0.6rem;
            border-radius: 8px;
            font-size: 0.9rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


def format_currency_abbr(raw_currency: str) -> str:
    """Extrage doar abrevierea standard (ex. BWP, INR, USD) fără numele complet al monedei."""
    if not raw_currency:
        return ""
    val = str(raw_currency).strip()
    mapping = {
        "Indian Rupees(Rs.)": "INR",
        "Dollar($)": "USD",
        "Pounds(£)": "GBP",
        "Pounds()": "GBP",
        "Brazilian Real(R$)": "BRL",
        "Emirati Diram(AED)": "AED",
        "Rand(R)": "ZAR",
        "NewZealand($)": "NZD",
        "Turkish Lira(TL)": "TRY",
        "Botswana Pula(P)": "BWP",
        "Indonesian Rupiah(IDR)": "IDR",
        "Qatari Rial(QR)": "QAR",
        "Sri Lankan Rupee(LKR)": "LKR",
    }
    if val in mapping:
        return mapping[val]
    match = re.search(r"\(([^)]+)\)", val)
    return match.group(1).strip() if match else val[:4].upper()


def price_symbols(price_range: int) -> str:
    try:
        pr = int(price_range)
        if 1 <= pr <= 4:
            return "$" * pr + "·" * (4 - pr)
    except (TypeError, ValueError):
        pass
    return "N/A"


# --- Inițializare stare sesiune ---
if "users_registry" not in st.session_state:
    st.session_state.users_registry = {
        "user_1": {
            "label": "Alex (New Delhi • Cină & Rezervări)",
            "city": "New Delhi",
            "price": 2,
            "cuisines": ["Italian", "Mediterranean"],
            "booking": True,
            "delivery": False,
        },
        "user_2": {
            "label": "Maria (New Delhi • Comandă Acasă)",
            "city": "New Delhi",
            "price": 2,
            "cuisines": ["Italian", "Pizza"],
            "booking": False,
            "delivery": True,
        },
        "user_3": {
            "label": "Andrei (Makati City • Gourmet)",
            "city": "Makati City",
            "price": 3,
            "cuisines": ["Japanese", "Sushi"],
            "booking": True,
            "delivery": False,
        },
        "user_cold_start": {
            "label": "Cont Nou (Cold Start • Fără istoric)",
            "city": "New Delhi",
            "price": 2,
            "cuisines": ["Italian"],
            "booking": False,
            "delivery": False,
        },
    }

if "active_user" not in st.session_state:
    st.session_state.active_user = "user_1"

if "selected_restaurant" not in st.session_state:
    st.session_state.selected_restaurant = None

if "toast_msg" not in st.session_state:
    st.session_state.toast_msg = ""

if st.session_state.toast_msg:
    st.toast(st.session_state.toast_msg)
    st.session_state.toast_msg = ""

# --- HEADER APLICAȚIE ---
st.markdown(
    """
    <div class="navbar-box">
        <div class="navbar-title">🍽️ DineMatch</div>
        <div class="navbar-sub">Recomandări inteligente de restaurante adaptate gusturilor, bugetului și contextului tău</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- BARA SUPERIOARĂ: Cont Utilizator & Onboarding ---
top_col1, top_col2, top_col3 = st.columns([2.2, 1.3, 1.5])

with top_col1:
    user_ids = list(st.session_state.users_registry.keys())
    current_idx = user_ids.index(st.session_state.active_user) if st.session_state.active_user in user_ids else 0
    chosen_user = st.selectbox(
        "Cont activ",
        options=user_ids,
        index=current_idx,
        format_func=lambda uid: st.session_state.users_registry[uid]["label"],
    )
    if chosen_user != st.session_state.active_user:
        st.session_state.active_user = chosen_user
        st.session_state.selected_restaurant = None
        preset = st.session_state.users_registry[chosen_user]
        st.session_state.filter_city = preset["city"]
        st.session_state.filter_price = preset["price"]
        st.session_state.filter_booking = preset["booking"]
        st.session_state.filter_delivery = preset["delivery"]
        st.rerun()

with top_col2:
    st.write("")
    st.write("")
    with st.popover("➕ Cont nou (Onboarding)", use_container_width=True):
        st.markdown("#### Chestionar preferințe culinare")
        st.caption("Configurează profilul inițial pentru strategia User Cold Start.")
        ob_name = st.text_input("Nume / ID utilizator", placeholder="ex: elena_pop")
        ob_city = st.selectbox(
            "Orașul tău",
            ["New Delhi", "Gurgaon", "Noida", "Makati City", "Mandaluyong City", "Jakarta"],
        )
        ob_price = st.select_slider(
            "Buget preferat",
            options=[1, 2, 3, 4],
            value=2,
            format_func=lambda x: f"Nivel {x} ({'$' * x})",
        )
        ob_cuisines = st.multiselect(
            "Bucătării favorite",
            [
                "Italian",
                "North Indian",
                "Chinese",
                "Japanese",
                "Pizza",
                "Mediterranean",
                "Fast Food",
                "Cafe",
                "Desserts",
                "Seafood",
            ],
            default=["Italian"],
        )
        if st.button("Creează cont și aplică", type="primary", use_container_width=True):
            clean_id = re.sub(r"[^a-zA-Z0-9_\-]", "_", ob_name.strip().lower())
            if not clean_id:
                st.error("Introdu un nume valid.")
            else:
                try:
                    client.send(
                        Batch([
                            AddUser(clean_id),
                            SetUserValues(
                                clean_id,
                                {
                                    "city": ob_city,
                                    "preferred_price_range": int(ob_price),
                                    "preferred_cuisines": ob_cuisines,
                                },
                                cascade_create=True,
                            ),
                        ])
                    )
                    st.session_state.users_registry[clean_id] = {
                        "label": f"{ob_name.strip()} ({ob_city} • Cont Nou)",
                        "city": ob_city,
                        "price": int(ob_price),
                        "cuisines": ob_cuisines,
                        "booking": False,
                        "delivery": False,
                    }
                    st.session_state.active_user = clean_id
                    st.session_state.filter_city = ob_city
                    st.session_state.filter_price = int(ob_price)
                    st.session_state.filter_booking = False
                    st.session_state.filter_delivery = False
                    st.session_state.toast_msg = f"Contul '{ob_name.strip()}' a fost creat!"
                    st.rerun()
                except APIException as e:
                    st.error(f"Eroare la crearea contului: {e}")

with top_col3:
    st.write("")
    st.write("")
    with st.popover("🎯 Cazuri rapide din prezentare", use_container_width=True):
        st.markdown("#### Scenarii demonstrative")
        if st.button("Caz 1: Cină cu rezervare (New Delhi)", use_container_width=True):
            st.session_state.active_user = "user_1"
            st.session_state.filter_city = "New Delhi"
            st.session_state.filter_price = 2
            st.session_state.filter_booking = True
            st.session_state.filter_delivery = False
            st.session_state.filter_cuisine = "Toate"
            st.rerun()
        if st.button("Caz 2: Comandă acasă (Livrare)", use_container_width=True):
            st.session_state.active_user = "user_2"
            st.session_state.filter_city = "New Delhi"
            st.session_state.filter_price = 3
            st.session_state.filter_booking = False
            st.session_state.filter_delivery = True
            st.session_state.filter_cuisine = "Toate"
            st.rerun()
        if st.button("Caz 3: Utilizator nou (Cold Start)", use_container_width=True):
            st.session_state.active_user = "user_cold_start"
            st.session_state.filter_city = "New Delhi"
            st.session_state.filter_price = 2
            st.session_state.filter_booking = False
            st.session_state.filter_delivery = False
            st.session_state.filter_cuisine = "Italian"
            st.rerun()

# --- Inițializare valori implicite filtre ---
default_profile = st.session_state.users_registry.get(
    st.session_state.active_user,
    {"city": "New Delhi", "price": 3, "cuisines": [], "booking": False, "delivery": False},
)
st.session_state.setdefault("filter_city", default_profile["city"])
st.session_state.setdefault("filter_price", default_profile["price"])
st.session_state.setdefault("filter_booking", default_profile["booking"])
st.session_state.setdefault("filter_delivery", default_profile["delivery"])
st.session_state.setdefault("filter_cuisine", "Toate")

# --- ZONA DE FILTRARE CONTEXTUALĂ (stil aplicație clasică) ---
with st.container(border=True):
    f1, f2, f3, f4, f5 = st.columns([1.4, 1.4, 1.2, 1.1, 1.1])

    with f1:
        city_options = ["Toate orașele", "New Delhi", "Gurgaon", "Noida", "Makati City", "Mandaluyong City", "Jakarta"]
        city_idx = city_options.index(st.session_state.filter_city) if st.session_state.filter_city in city_options else 0
        selected_city = st.selectbox("📍 Oraș", city_options, index=city_idx)
        st.session_state.filter_city = selected_city

    with f2:
        cuisine_options = [
            "Toate",
            "Italian",
            "North Indian",
            "Chinese",
            "Japanese",
            "Pizza",
            "Mediterranean",
            "Fast Food",
            "Cafe",
            "Desserts",
            "Seafood",
        ]
        c_idx = cuisine_options.index(st.session_state.filter_cuisine) if st.session_state.filter_cuisine in cuisine_options else 0
        selected_cuisine = st.selectbox("🍝 Specific culinar", cuisine_options, index=c_idx)
        st.session_state.filter_cuisine = selected_cuisine

    with f3:
        selected_price = st.select_slider(
            "💳 Buget maxim",
            options=[1, 2, 3, 4],
            value=st.session_state.filter_price,
            format_func=lambda x: "$" * x,
        )
        st.session_state.filter_price = selected_price

    with f4:
        st.write("")
        st.write("")
        only_booking = st.toggle("📅 Rezervare masă", value=st.session_state.filter_booking)
        st.session_state.filter_booking = only_booking

    with f5:
        st.write("")
        st.write("")
        only_delivery = st.toggle("🛵 Livrare online", value=st.session_state.filter_delivery)
        st.session_state.filter_delivery = only_delivery

# --- Construire expresie ReQL în fundal (invizibilă pentru utilizator) ---
conditions = [f"'Price_range' <= {selected_price}"]
if selected_city != "Toate orașele":
    conditions.append(f"'City' == \"{selected_city}\"")
if selected_cuisine != "Toate":
    conditions.append(f'"{selected_cuisine}" in \'Cuisines\'')
if only_booking:
    conditions.append("'Has_Table_booking' == true")
if only_delivery:
    conditions.append("'Has_Online_delivery' == true")

reql_filter = " and ".join(conditions)

# --- Afișare detalii restaurant selectat (dacă utilizatorul a dat click pe "Vezi detalii") ---
if st.session_state.selected_restaurant:
    sel = st.session_state.selected_restaurant
    with st.container(border=True):
        d_col1, d_col2 = st.columns([4, 1])
        with d_col1:
            st.subheader(f"📌 {sel['name']}")
            st.write(f"**Adresă:** {sel['address']} • **Zonă:** {sel['locality']}, {sel['city']}")
            st.write(
                f"**Specific:** {', '.join(sel['cuisines']) if sel['cuisines'] else 'Nespecificat'} | "
                f"**Cost estimat (2 pers.):** {sel['avg_cost']} {sel['currency_abbr']} | "
                f"**Rating:** {sel['rating']} / 5 ({sel['votes']} recenzii)"
            )
        with d_col2:
            if st.button("Închide detaliile", use_container_width=True):
                st.session_state.selected_restaurant = None
                st.rerun()

# --- Interogare Recombee ---
try:
    response = client.send(
        RecommendItemsToUser(
            st.session_state.active_user,
            count=6,
            filter=reql_filter,
            return_properties=True,
            cascade_create=True,
        )
    )
    recomm_id = response.get("recommId")
    recomms = response.get("recomms", [])
except APIException as e:
    st.error(f"Nu s-au putut încărca recomandările: {e}")
    st.stop()

st.subheader("Recomandate pentru tine")

if not recomms:
    st.info("Nu am găsit restaurante care să respecte toate filtrele selectate. Încearcă să relaxezi bugetul sau opțiunile de livrare/rezervare.")
else:
    cols = st.columns(2)
    for idx, item in enumerate(recomms):
        item_id = item["id"]
        props = item.get("values") or {}

        name = props.get("Restaurant_Name", f"Restaurant #{item_id}")
        city = props.get("City", "N/A")
        locality = props.get("Locality", "")
        address = props.get("Address", "Adresă indisponibilă")
        cuisines = props.get("Cuisines") or []
        price_range = props.get("Price_range", 0)
        avg_cost = props.get("Average_Cost_for_two", 0)
        currency_abbr = format_currency_abbr(props.get("Currency", ""))
        rating = props.get("Aggregate_rating", 0.0)
        votes = props.get("Votes", 0)
        has_booking = bool(props.get("Has_Table_booking", False))
        has_delivery = bool(props.get("Has_Online_delivery", False))

        with cols[idx % 2]:
            with st.container(border=True):
                h1, h2 = st.columns([3.5, 1])
                with h1:
                    st.markdown(f"### {name}")
                    st.caption(f"📍 {locality}, {city}" if locality else f"📍 {city}")
                with h2:
                    rating_display = f"★ {rating:.1f}" if rating > 0 else "Nou"
                    st.markdown(f"<div style='text-align:right;'><span class='rating-pill'>{rating_display}</span></div>", unsafe_allow_html=True)

                # Tag-uri pentru specific culinar și servicii
                badges_html = ""
                for c in cuisines[:3]:
                    badges_html += f"<span class='badge badge-blue'>{c}</span>"
                if has_booking:
                    badges_html += "<span class='badge badge-green'>Rezervare masă</span>"
                if has_delivery:
                    badges_html += "<span class='badge badge-amber'>Livrare online</span>"
                if not badges_html:
                    badges_html = "<span class='badge badge-gray'>Specific variat</span>"
                st.markdown(badges_html, unsafe_allow_html=True)

                st.write(
                    f"**Buget:** {price_symbols(price_range)}  •  "
                    f"**Cost pt. 2:** {avg_cost} {currency_abbr}  •  "
                    f"**Recenzii:** {votes}"
                )

                act1, act2 = st.columns(2)
                with act1:
                    if st.button("Vezi detalii", key=f"details_{item_id}_{idx}", use_container_width=True):
                        client.send(
                            AddDetailView(
                                st.session_state.active_user,
                                item_id,
                                recomm_id=recomm_id,
                                cascade_create=True,
                            )
                        )
                        st.session_state.selected_restaurant = {
                            "name": name,
                            "city": city,
                            "locality": locality,
                            "address": address,
                            "cuisines": cuisines,
                            "avg_cost": avg_cost,
                            "currency_abbr": currency_abbr,
                            "rating": rating,
                            "votes": votes,
                        }
                        st.session_state.toast_msg = f"Vizualizare înregistrată pentru {name}"
                        st.rerun()

                with act2:
                    if st.button("❤️ Recomandă-mi similare", key=f"like_{item_id}_{idx}", use_container_width=True):
                        client.send(
                            AddRating(
                                st.session_state.active_user,
                                item_id,
                                rating=1.0,
                                recomm_id=recomm_id,
                                cascade_create=True,
                            )
                        )
                        st.session_state.toast_msg = f"Preferință salvată pentru {name}! Lista s-a actualizat."
                        st.rerun()