# DineMatch

Sistem hibrid de recomandare a restaurantelor bazat pe **Recombee API** și **Streamlit**.

## 1. Setup mediu virtual (`.venv`)

```bash
python3 -m venv .venv
source .venv/bin/activate  # macOS / Linux
# .venv\Scripts\activate   # Windows

pip install pandas recombee-api-client streamlit
```

## 2. Configurare Recombee

Workspace-ul este deja populat în cloud:
* **Database ID:** `dinematch-dev`
* **Region:** `EU_WEST`
* **Dashboard:** [Recombee Admin UI](https://www.recombee.com/)

Opțional, poți suprascrie credențialele prin variabile de mediu înainte de pornire:

```bash
export RECOMBEE_DB_ID="dinematch-dev"
export RECOMBEE_PRIVATE_TOKEN="<token>"
```

## 3. Pornire aplicație

```bash
streamlit run app.py
```

După pornire, accesează în browser: **`http://localhost:8501`**

## 4. Structura proiectului (unde modifici)

* **`app.py`** — interfața principală Streamlit, filtrele contextuale (`ReQL`), onboarding-ul de cold start și trimiterea interacțiunilor live (`AddDetailView`, `AddRating`).
* **`user_interactions.py`** — script de populare utilizatori de test (`user_1`..`user_3`, `user_cold_start`) și interacțiuni sintetice.
* **Script ingestie dataset** — citește `Dataset .csv`, curăță câmpurile (`Cuisines` ca `set`, câmpurile *Yes/No* ca `boolean`) și trimite restaurantele în `Batch` către Recombee *(nu mai trebuie rerulat decât dacă resetezi baza de date)*.

## 5. Scenarii rapide de testat în UI

Din meniul **Cazuri rapide din prezentare** (bara de sus a aplicației) poți testa direct:
1. **Cină cu rezervare:** `New Delhi`, `Price_range <= 2`, `Has_Table_booking == true`
2. **Comandă acasă:** filtrare după `Has_Online_delivery == true` + istoric colaborativ
3. **Utilizator nou (Cold Start):** profil fără istoric + chestionar de preferințe culinare