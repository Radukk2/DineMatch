# DineMatch

Sistem hibrid de recomandare a restaurantelor bazat pe **Recombee API**, cu interfață web (Flask + HTML/CSS/JS).

## 1. Setup mediu virtual (`venv`)

```bash
python3 -m venv venv
source venv/bin/activate

pip install -r requirements.txt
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
cd /mnt/c/Users/alexa/Desktop/MASTER/SR/DineMatch
bash start.sh
```

Scriptul folosește `venv/` (îl creează dacă nu există), instalează doar dependențele lipsă și pornește serverul.
Dacă lipsește suportul pentru venv: `sudo apt install python3-venv`.

Sau manual, cu `venv` activat:

```bash
python3 server.py
```

Browserul se deschide automat la **`http://localhost:5000`** (dacă nu, deschide adresa manual).

Versiunea veche (Streamlit) rămâne disponibilă: `streamlit run app.py` → `http://localhost:8501`.

## 4. Structura proiectului (unde modifici)

* **`server.py`** — server Flask: endpoint-uri `/api/recommend`, `/api/view`, `/api/like`, `/api/users`; construiește filtrul `ReQL` și apelează Recombee.
* **`static/`** — interfața web (`index.html`, `style.css`, `app.js`), fără pas de build.
* **`app.py`** — interfața veche Streamlit, filtrele contextuale (`ReQL`), onboarding-ul de cold start și trimiterea interacțiunilor live (`AddDetailView`, `AddRating`).
* **`user_interactions.py`** — script de populare utilizatori de test (`user_1`..`user_3`, `user_cold_start`) și interacțiuni sintetice.
* **Script ingestie dataset** — citește `Dataset .csv`, curăță câmpurile (`Cuisines` ca `set`, câmpurile *Yes/No* ca `boolean`) și trimite restaurantele în `Batch` către Recombee *(nu mai trebuie rerulat decât dacă resetezi baza de date)*.

## 5. Scenarii rapide de testat în UI

Din panoul **Scenarii din prezentare** (dreapta sus) poți testa direct:
1. **Cină cu rezervare:** `New Delhi`, `Price_range <= 2`, `Has_Table_booking == true`
2. **Comandă acasă:** filtrare după `Has_Online_delivery == true` + istoric colaborativ
3. **Utilizator nou (Cold Start):** profil fără istoric + chestionar de preferințe culinare

Butonul **Sub capotă** (deasupra listei) afișează utilizatorul activ, filtrul ReQL trimis și `recommId`-ul — util la prezentare.
