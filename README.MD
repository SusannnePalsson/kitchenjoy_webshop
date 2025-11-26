# Susannes KitchenJoy Webshop

FastAPI + SQLite + Vanilla JS Webshop

## Projektbeskrivning

Susannes KitchenJoy är en komplett webbshop utvecklad i utbildningssyfte med:

kundvy (produkter, kundvagn, beställning, orderhistorik)

adminpanel

kampanjhantering

lagerstyrning

Projektet består av:

 Backend (FastAPI, Python)
 Frontend (HTML, CSS, JavaScript)
 SQLite databas
 JWT-baserad inloggning
 Rollbaserad åtkomst (admin / staff / customer)

## Funktioner
### Kund

Registrera konto (via admin)

Logga in

Visa produkter

Lägg i kundvagn

Uppdatera antal i kundvagn

Ta bort från kundvagn

Checkout

Orderhistorik

Orderdetaljer

🛠 Admin

Hantera produkter

Uppdatera pris

Uppdatera lager

Skapa kund + konto

Hantera kampanjer

Koppla användare ↔ kund

### Staff

Logga in

Uppdatera lager

Kan inte:

skapa användare

ändra priser

hantera kampanjer

se orderhistorik

### Teknikstack

Backend

Python 3

FastAPI

Uvicorn

SQLite

JWT (OAuth2)

Frontend

HTML5

CSS3

Vanilla JavaScript (ES6)

Fetch API

## Installation (utvecklingsmiljö)
1. Klona repo
git clone https://github.com/<user>/kitchenjoy_webshop.git
cd kitchenjoy_webshop

2. Skapa virtuell miljö
python -m venv .venv

3. Aktivera

Windows PowerShell:

.venv\Scripts\Activate.ps1

4. Installera dependencies
pip install -r requirements.txt

5. Starta backend
uvicorn backend.main:app --reload


Backend kör nu på:

http://127.0.0.1:8000

## Frontend

Frontend serveras av FastAPI:

http://127.0.0.1:8000/frontend/


Indexfil:

frontend/index.html

🗄 Databas

SQLite databas:

kitchenjoy.db

Viktiga tabeller

Users

Customers

Products

ProductCategories

MarketingCampaigns

Carts

CartItems

Transactions

TransactionDetails

PaymentMethods

OrderStatuses

## Roller & behörigheter
Roll	Behörigheter
customer	köpa varor, kundvagn, orderhistorik
staff	uppdatera lager
admin	full kontroll
### Inloggning & Auth

JWT Tokens

OAuth2PasswordBearer

Token lagras i localStorage

### Kundvagnslogik

en öppen kundvagn per användare

vid checkout:

lager reduceras

kundvagn töms

Transaction + TransactionDetails skapas

### API-testning

Swagger UI finns på:

http://127.0.0.1:8000/docs

## Projektstruktur
kitchenjoy_webshop/
│
├── backend/
│   ├── main.py            # API
│   ├── db.py              # DB connection
│   ├── schemas.py         # Pydantic modeller
│   ├── auth.py            # Autentisering
│   └── migration.sql      # DB setup
│
├── frontend/
│   ├── index.html
│   ├── app.js
│   ├── styles.css
│   └── images/
│       └── logo.png
│
├── kitchenjoy.db
├── README.md
└── requirements.txt

## GitHub arbetsflöde

Standardflöde:

git pull
git add .
git commit -m "beskrivning"
git push


Branch-strategi rekommenderas:

main  ← produktionsklar
dev   ← utveckling
feature/* ← en uppgift per gren

## TODO / framtida utveckling

Produktbilder

Kundregistrering i UI

Bättre kampanjhantering

Orderhantering i admin

Leveransalternativ

E-postbekräftelse

Sökfunktion

Kategorifilter

## Credits

Designat och utvecklat av: Susanne "KitchenJoy" Pålsson


```bash
cd kitchenjoy_webshop
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
