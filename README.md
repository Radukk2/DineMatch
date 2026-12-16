# DineMatch

Sistem **hibrid** de recomandare a restaurantelor: filtrare colaborativă prin **Recombee API** + componentă **content-based** calculată local, combinate printr-o pondere care se adaptează la istoricul fiecărui utilizator. Interfață web: Flask + HTML/CSS/JS (fără pas de build).

---

## 1. Instalare și pornire

```bash
cp .env.example .env          # apoi completează RECOMBEE_PRIVATE_TOKEN
bash start.sh                 # creează venv/ dacă lipsește, instalează dependențele, pornește serverul
```

Aplicația se deschide la **`http://localhost:5050`** (portul se poate schimba cu variabila `PORT`). Funcționează pe Linux și WSL; în WSL se deschide automat browserul din Windows.

Manual, fără script:

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python3 server.py
```

### Configurare (chei)

Cheile **nu** stau în cod și nici în istoricul Git. Toate scripturile le citesc prin `config.py` din fișierul local `.env`, ignorat de Git:

| Variabilă | Valoare |
|---|---|
| `RECOMBEE_DB_ID` | `dinematch-dev` |
| `RECOMBEE_PRIVATE_TOKEN` | din Recombee Admin UI → *Settings → API ID & Tokens* |

Regiunea bazei de date este `EU_WEST`.

---

## 2. Pipeline de date

Baza `dinematch-dev` e deja populată. Scripturile se rulează doar la o bază nouă/resetată, **în această ordine**:

| # | Script | Ce face |
|---|---|---|
| 1 | `recombee_properties.py` | Definește schema itemilor în Recombee (13 proprietăți: nume, oraș, adresă, bucătării ca `set`, preț, rating, voturi, rezervare/livrare ca `boolean` etc.). |
| 2 | `recombee_items.py` | Citește `Dataset.csv`, curăță datele și trimite cele 9.551 de restaurante în loturi (`Batch`) de câte 100. |
| 3 | `seed_demo.py` | Creează proprietățile utilizatorilor, utilizatorii de prezentare și utilizatorii sintetici, cu interacțiunile lor. **Se poate rerula oricând** — readuce datele demo la starea inițială (recomandat înainte de prezentare). |

```
Dataset.csv ──► recombee_properties.py ──► recombee_items.py ──► Recombee (items)
                                                                   │
demo_data.py ──► seed_demo.py ─────────────────────────────────────┤ (users + interacțiuni)
                                                                   ▼
Dataset.csv ──► content_based.py ──┐                        RecommendItemsToUser
                                   ├──► server.py (hibrid) ◄───────┘
                      static/ ◄────┘   /api/recommend, /api/like, /api/view, ...
```

---

## 3. Dataset-ul

Sursa: **Zomato Restaurants** (`Dataset.csv`, 9.551 rânduri, câte unul per restaurant — fiecare filială are ID propriu).

| Indicator | Valoare |
|---|---|
| Restaurante | 9.551 (ID-uri unice) |
| Orașe / țări / monede | 141 / 15 / 12 |
| Orașe dominante | New Delhi 5.473, Gurgaon 1.118, Noida 1.080 |
| Bucătării distincte | 145 (top: North Indian 3.960, Chinese 2.735, Fast Food 1.986) |
| Nivel de preț 1 / 2 / 3 / 4 | 4.444 / 3.113 / 1.408 / 586 |
| Cu rezervare masă / livrare online | 12,1% / 25,7% |

**Exemplu de item** (după transformare, așa cum ajunge în Recombee):

```json
{
  "itemId": "301700",
  "Restaurant_Name": "Big Yellow Door",
  "City": "New Delhi",
  "Cuisines": ["Cafe", "Italian", "Fast Food"],
  "Price_range": 2,
  "Average_Cost_for_two": 600,
  "Currency": "Indian Rupees(Rs.)",
  "Aggregate_rating": 4.3,
  "Votes": 3986,
  "Has_Table_booking": false,
  "Has_Online_delivery": false
}
```

### Cazuri particulare și cum le tratăm

| Caz | Exemplu din date | Tratare |
|---|---|---|
| **Rating 0 = „Not rated”**, nu nota 0 | 2.148 restaurante, ex. *Sandubas Café* (Brasília): rating 0.0, 2 voturi | În CBF, voturile lor nu intră în media bayesiană; în interfață apar cu eticheta „Nou”. |
| **Long tail** extrem | 10% dintre restaurante adună 65% din voturi; mediana = 31 voturi; 3.088 au sub 10 voturi | Modul descoperire (vezi §6). |
| **Bucătării lipsă** | 9 restaurante, ex. *Cookie Shoppe* (Albany) | `Cuisines = []`; similaritatea e 0, rămân recomandabile prin calitate/preț. |
| **Mai multe bucătării** într-un câmp text | `"Mughlai, North Indian"` | Transformat în `set` (Recombee) și vector TF-IDF (CBF). |
| **Encoding corupt** | 103 nume, ex. `Caf�� Daniel Briand`, moneda `Pounds(��)` | Numele rămân ca în sursă; moneda e normalizată la `GBP`. |
| **Lanțuri cu multe filiale** | *Big Yellow Door*, *Domino's Pizza* — ID-uri diferite | Tratate ca itemi separați (adrese/ratinguri diferite). |
| **Monede diferite** | INR 8.652, USD 482, GBP 80, BRL 60 | Costul nu se compară între țări; filtrarea folosește `Price_range` (1–4), comparabil peste tot. |
| **ID-uri** | `Restaurant ID` numeric | Normalizat cu regex la caracterele permise de Recombee (același ID în CBF și Recombee). |

---

## 4. Modelul utilizatorului

| Ce colectăm | Când | Unde se stochează | Cum se folosește |
|---|---|---|---|
| `name`, `city`, `preferred_price_range`, `preferred_cuisines` | Chestionarul de onboarding („Cont nou”) | Proprietăți ale utilizatorului în **Recombee** | Profilul CBF (bucătării + buget); serverul le recitește din Recombee la fiecare cerere, deci supraviețuiesc unui restart. |
| **DetailView** | La deschiderea detaliilor unui restaurant | Interacțiune în Recombee (cu `recommId`) | Semnal implicit pentru CF; crește α. |
| **Rating** (−1 … 1) | „Îmi place” = 1.0; datele sintetice au și ratinguri negative | Interacțiune în Recombee | CF + profilul CBF (bucătăriile restaurantelor apreciate se adaugă la profil). |
| Filtre de context (oraș, buget, rezervare, livrare, bucătărie) | La fiecare căutare | Nu se stochează | Filtru ReQL în Recombee și același filtru în CBF. |

`recommId` leagă fiecare interacțiune de recomandarea care a produs-o, ca Recombee să poată măsura succesul recomandărilor.

---

## 5. Algoritmul hibrid

Din interfață, la **Algoritm**, se poate alege oricare dintre cele trei variante (pentru comparație live):

| Mod | Sursa |
|---|---|
| **Colaborativ** | Doar Recombee, logic `recombee:personal`. |
| **Conținut** | Doar `content_based.py`. |
| **Hibrid** (implicit) | Combinația ponderată de mai jos. |

### Pseudocod

```
RECOMANDĂ(u, filtre, k):
    # 1. Un singur apel Batch la Recombee
    cf_list   ← Recombee.RecommendItemsToUser(u, 40, filter=ReQL(filtre), logic="recombee:personal")
    istoric   ← Recombee.ListUserRatings(u) ∪ Recombee.ListUserDetailViews(u)
    preferințe← Recombee.GetUserValues(u)

    # 2. Componenta colaborativă: scor din poziție
    pentru fiecare item i la poziția r în cf_list:
        CF(i) ← 1 − r / |cf_list|

    # 3. Componenta content-based (locală, pe Dataset.csv)
    profil ← Σ IDF(c)  pentru c ∈ preferințe.bucătării
           + Σ rating(j) · vec(j)  pentru j apreciat de u
    profil ← profil / ‖profil‖
    pentru fiecare restaurant i care trece de filtre:
        CBF(i) ← 0.6 · cos(profil, vec(i))            # potrivire de gust (TF-IDF pe bucătării)
               + 0.1 · (1 − |preț(i) − preț(u)| / 3)  # potrivire de buget
               + 0.3 · calitate(i)                    # sau noutate(i) în modul descoperire
    candidați ← cf_list ∪ top-40 după CBF
    CBF(i) ← CBF(i) / max CBF   (normalizat pe candidați)

    # 4. Ponderea se adaptează la istoric
    n ← |istoric|
    α ← 0                      dacă n = 0          (cold start → doar conținut)
    α ← min(0.6, 0.2 + 0.1·n)  altfel

    # 5. Combinare
    scor(i) ← α · CF(i) + (1 − α) · CBF(i)
    întoarce top-k după scor, cu sursa și motivul fiecărei recomandări
```

unde:

* `vec(i)` = vectorul TF-IDF al bucătăriilor restaurantului, `IDF(c) = ln(N / df(c)) + 1` — bucătăriile rare (ex. *Thai*) cântăresc mai mult decât cele omniprezente (*North Indian*);
* `calitate(i) = 0.5 · rating_bayesian/5 + 0.5 · ln(1+voturi)/ln(1+voturi_max)`, cu `rating_bayesian = (v·R + 50·C)/(v + 50)` (C = media ratingurilor);
* `noutate(i) = 1 − ln(1+voturi)/ln(1+voturi_max)`.

Fiecare card arată sursa (👥 Colaborativ, 🧩 Conținut, ⚡ Hibrid = ambele componente au contribuit) și motivul („Se potrivește cu gusturile tale: Italian”, „Utilizatori cu gusturi asemănătoare l-au apreciat”). Panoul de detalii arată scorurile CF / CBF / hibrid, iar **Sub capotă** afișează α, numărul de interacțiuni și filtrul ReQL trimis.

> Notă: fără parametrul `logic`, Recombee folosește implicit `recombee:default`, care este el însuși un ansamblu (CF + content-based + popularitate). Hibridul nostru face combinarea **explicită și controlabilă**, iar profilul din chestionar este folosit direct.

---

## 6. Cold start și long tail

| Problemă | Abordare |
|---|---|
| **Utilizator nou** (cold start) | α = 0 → recomandări doar pe conținut, din preferințele din chestionar. Cu fiecare interacțiune α crește (0.3 → 0.4 → … → 0.6), iar CF capătă pondere. |
| **Restaurant nou / fără interacțiuni** (item cold start) | CF nu îl poate recomanda, dar CBF da — îl scorăm doar din atribute. Intră în listă prin reuniunea candidaților. |
| **Long tail** (popularitatea domină) | Butonul **Mod descoperire**: în Recombee `diversity = 0.7`, `rotation_rate = 0.8`; în CBF termenul de calitate e înlocuit cu noutatea, deci urcă restaurantele cu puține voturi. |
| **Puține date de interacțiune** | `seed_demo.py` generează 28 de utilizatori sintetici în 4 grupuri de gust din New Delhi (italian/pizza, north indian/mughlai, cafenele/deserturi, chinezesc/thai) — 261 de interacțiuni pe restaurante reale, inclusiv itemi din long tail și ratinguri negative. |

---

## 7. Scenarii pentru demo

Rulează `python3 seed_demo.py` înainte de prezentare. Scenariile sunt în panoul **Scenarii din prezentare**; butonul **Resetează istoricul** readuce utilizatorul curent la starea din seed (util între repetiții).

| # | Scenariu | Utilizator | Ce arăți |
|---|---|---|---|
| 1 | **Cină cu rezervare** | Alex (`user_1`) — a apreciat 3 pizzerii cu rezervare | Filtre contextuale (New Delhi, ≤ $$, rezervare). Comută *Colaborativ* ↔ *Conținut* ↔ *Hibrid* și compară listele. |
| 2 | **Comandă acasă** | Maria (`user_2`) — italian + un north indian | CF: restaurante apreciate de grupul italian; filtru de livrare. |
| 3 | **Evoluția recomandărilor** | Ioana (`user_evolution`) — profil North Indian, fără istoric | Lista inițială (α = 0, doar conținut) e north indian. Alege filtrul *Italian* și apreciază primele 2 restaurante. După fiecare apreciere apare bannerul „Ce s-a schimbat” (itemi noi, poziții ▲▼, creșterea lui α). Revino la *Toate*: lista nu mai e doar north indian — profilul s-a mutat spre gustul nou, iar CF contribuie acum cu ponderea α. La final, **Resetează istoricul**. |
| 4 | **Utilizator nou** | `user_cold_start` sau creează un cont nou | Cold start: doar conținut, explicat în *Sub capotă*. Activează **Mod descoperire** pentru long tail. |

Utilizatorii sintetici (`sim_*`) nu apar în interfață; există doar ca să ofere date pentru filtrarea colaborativă.

---

## 8. Structura proiectului

| Fișier | Rol |
|---|---|
| `server.py` | Server Flask: rutele API, filtrul ReQL, apelul Recombee și combinarea hibridă. |
| `content_based.py` | Componenta content-based (TF-IDF, profil, scor, filtre). |
| `demo_data.py` | Definiția utilizatorilor de prezentare și a celor sintetici (deterministă). |
| `seed_demo.py` | Populează/resetează utilizatorii și interacțiunile în Recombee. |
| `recombee_properties.py`, `recombee_items.py` | Pipeline-ul de încărcare a itemilor. |
| `config.py` | Citește `.env` și creează clientul Recombee. |
| `static/` | Interfața web (`index.html`, `style.css`, `app.js`). |
| `start.sh` | Pornire într-un singur pas. |

### API

| Metodă | Rută | Descriere |
|---|---|---|
| `GET` | `/api/meta` | Orașe, bucătării, scenarii, utilizatori (inclusiv conturile create, citite din Recombee). |
| `POST` | `/api/recommend` | `{user, filters, mode, discovery, count}` → recomandări cu scoruri, sursă și motiv. |
| `POST` | `/api/view` / `/api/like` | Trimite `AddDetailView` / `AddRating` (cu `recommId`). |
| `POST` | `/api/users` | Onboarding: creează utilizatorul și preferințele. |
| `POST` | `/api/users/<id>/reset` | Readuce utilizatorul la istoricul din seed. |
