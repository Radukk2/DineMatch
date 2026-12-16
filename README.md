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

Cheile **nu** stau în cod. Toate scripturile le citesc prin `config.py` din fișierul local `.env` (ignorat de Git):

```bash
cp .env.example .env
# apoi completează RECOMBEE_PRIVATE_TOKEN în .env
```

Tokenul se ia din Recombee Admin UI → *Settings → API ID & Tokens*.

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

* **`server.py`** — server Flask: endpoint-uri `/api/recommend`, `/api/view`, `/api/like`, `/api/users`; construiește filtrul `ReQL`, apelează Recombee și combină rezultatele (sistemul hibrid).
* **`content_based.py`** — componenta content-based, calculată local pe `Dataset.csv`.
* **`config.py`** — citește cheile din `.env` și creează clientul Recombee.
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

## 6. Cum funcționează recomandările (sistem hibrid)

Din interfață, la **Algoritm**, se poate alege una din trei variante:

| Mod | Ce face |
|---|---|
| **Colaborativ** | Doar Recombee (`RecommendItemsToUser`, logic `recombee:personal`), învățat din interacțiuni (vizualizări + aprecieri). |
| **Conținut** | Doar `content_based.py`: vector TF-IDF pe bucătării pentru fiecare restaurant, profil al utilizatorului din chestionar + restaurantele apreciate, scor = 0.6·similaritate cosinus + 0.1·potrivire buget + 0.3·calitate (rating bayesian + număr de voturi). |
| **Hibrid** (implicit) | Hibrid ponderat: `scor = α·CF + (1−α)·conținut`. α crește cu numărul de interacțiuni ale utilizatorului (`0.2 + 0.1·n`, maxim 0.6). Fără istoric (cold start) α = 0, deci sistemul trece automat pe conținut. |

Fiecare card arată sursa (👥 Colaborativ, 🧩 Conținut, ⚡ Hibrid) și motivul recomandării. În panoul de detalii apar scorurile celor două componente.

**Mod descoperire (long tail):** în Recombee folosește `diversity` + `rotation_rate`, iar în componenta de conținut înlocuiește calitatea cu noutatea (restaurante cu puține voturi).

Notă: chiar și fără parametrul `logic`, Recombee folosește implicit `recombee:default`, care este el însuși un ansamblu de filtrare colaborativă și modele content-based (cu fallback pe popularitate). Hibridul de mai sus face combinarea explicită și controlabilă.
