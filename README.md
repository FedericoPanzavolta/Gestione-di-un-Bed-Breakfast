# Locanda del Colle — Gestione di un Bed & Breakfast
 
Progetto per il corso di Basi di Dati. Applicazione web realizzata con Django (Python) su database MySQL.
 
Lo schema del database **non** è creato da Django: si crea con lo script `seed.sql` (generato da DB-MAIN), e i dati di prova si caricano con `popola.sql`. Django usa le tabelle esistenti e crea solo le proprie tabelle interne (sessioni, ecc.).
 
## Installazione e avvio
 
### 1. Database
 
Da lanciare in MySQL Workbench, **in quest'ordine**, i due script:
 
1. `seed.sql` — crea il database `bedandbreakfast` e tutte le tabelle, con i vincoli.
2. `popola.sql` — inserisce i dati di prova. Va eseguito **per intero**.
 
Da terminale:
 
```bash
mysql -u root -p < seed.sql
mysql -u root -p < popola.sql
```
 
### 2. Ambiente Python
 
Con **uv**:
 
```bash
uv sync
```
 
Oppure con **pip**:
 
```bash
python -m venv .venv
# Windows:      .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install "django<6.0.8" mysqlclient python-decouple
```
 
`mysqlclient` su Linux richiede le librerie di sviluppo di MySQL (ad esempio `libmysqlclient-dev`); su Windows e macOS di norma si installa direttamente.
 
### 3. Configurazione
 
Nella cartella del progetto (quella con `manage.py`) crea un file `.env` con i dati di accesso al database:
 
```
DB_HOST=localhost
DB_PORT=3306
DB_NAME=bedandbreakfast
DB_USER=root
DB_PASSWORD=la_tua_password
```
 
### 4. Tabelle interne di Django
 
```bash
python manage.py migrate
```

(Con uv: `uv run python manage.py migrate`.)
 
Questo comando crea soltanto le tabelle di servizio di Django (sessioni, autenticazione, ecc.): le tabelle dell'applicazione sono già state create da `seed.sql` e Django non le modifica. Se ricrei il database con `seed.sql`, ripeti anche questo passaggio.
 
### 5. Avvio
 
```bash
python manage.py runserver
```

(Con uv: `uv run python manage.py runserver`.)
 
Apri `http://127.0.0.1:8000/` nel browser.
 
## Credenziali di prova
 
L'accesso è unico per ospiti e personale.
 
| Ruolo | E-mail | Password |
|---|---|---|
| Amministratore | `anna.admin@locanda.it` | `test1234` |
| Receptionist | `giulia.reception@locanda.it` | `test1234` |
| Receptionist | `elena.reception@locanda.it` | `test1234` |
| Addetto alle pulizie | `marco.pulizie@locanda.it` | `test1234` |
| Addetto alle pulizie | `chiara.pulizie@locanda.it` | `test1234` |
| Ospite | `luca.ferrari@example.com` | `ospite123` |
| Ospite | `sara.colombo@example.com` | `ospite123` |
| Ospite | `paolo.russo@example.com` | `ospite123` |
 
`davide.reception@locanda.it` (password `test1234`) è un membro del personale **disattivato**: non può accedere. Gli altri ospiti hanno e-mail del tipo `nome.cognome@example.com` e password `ospite123`.
 
## Ripristinare i dati di prova
 
Per riportare il database alla situazione iniziale basta rieseguire `popola.sql`: svuota tutte le tabelle e le ripopola. Le date di prenotazioni, pagamenti, recensioni e pulizie sono calcolate rispetto al giorno di esecuzione.
 
Per ricreare anche lo schema, riesegui `seed.sql` (cancella e ricrea il database), poi `popola.sql`, successivamente, eseguire nuovamente il punto 4.
 
## Struttura del progetto
 
- `seed.sql` — schema del database (tabelle e vincoli).
- `popola.sql` — dati di prova.
- `BnB/` — configurazione del progetto Django.
- `BedAndBreakfast/models.py` — un modello per ogni tabella.
- `BedAndBreakfast/views.py` — una funzione per ogni operazione (ospite, receptionist, addetto alle pulizie, amministratore).
- `BedAndBreakfast/urls.py` — indirizzi delle pagine.
- `BedAndBreakfast/templates/` — pagine HTML, divise per ruolo (`ospiti`, `receptionist`, `pulizie`, `admin`).
