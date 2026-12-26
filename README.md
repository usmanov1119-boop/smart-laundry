
## Video Exam(Smart Laundry)
[Watch on YouTube my video exam](https://youtu.be/Fg2Zdj2c4pQ?si=NVlu1s7TTzjEmgm5)
# Smart Laundry Service


Flask + SQLite web app: choose garments and laundry services, add extras, get an automatic price,
track order status, receive notifications, print a receipt.

## Run
    pip install -r requirements.txt
    python seed_demo.py     # optional demo data
    python app.py           # open http://127.0.0.1:5000
Accounts: `admin / admin123` (staff), `demo / demo123` (customer).

## Tests (10 scenario groups, 26 tests)
    python -m unittest -v

## Design patterns (10)
| Type | Pattern | File |
|---|---|---|
| Creational | Singleton (AppConfig, Database) | patterns/singleton.py |
| Creational | Factory Method (ServiceFactory) | patterns/factory.py |
| Creational | Builder (OrderBuilder) | patterns/builder.py |
| Structural | Decorator (extras) | patterns/decorator.py |
| Structural | Facade (LaundryFacade) | patterns/facade.py |
| Structural | Adapter (foreign SMS gateway) | patterns/adapter.py |
| Behavioral | Command (undoable staff actions) | patterns/command.py |
| Behavioral | Strategy (discounts) | patterns/strategy.py |
| Behavioral | State (order status) | patterns/state.py |
| Behavioral | Observer (notifications, loyalty) | patterns/observer.py |

UML: docs/uml_class_diagram.png. Full report: docs/Project_Report.docx


## Front-end (English UI, prices in ₸)

Server-rendered Flask templates + vanilla JS, no build step (`static/style.css`, `static/js/*.js`, `templates/`).

| Page | Route | Notes |
|---|---|---|
| Home (hero, catalogue, calculator, before/after, FAQ) | `/` | calculator uses the real `/api/price` |
| Services (search, filters, cart) | `/services` | prices come from `ServiceFactory` via `catalog.py` |
| 5-step checkout | `/orders/new` | items + promo go to the real back-end |
| Cabinet (orders, addresses, payment, notifications, bonuses, profile) | `/dashboard` | repeat order via `/api/orders/<id>/items` |
| Order tracking (7-step timeline) | `/orders/<id>` | 5 DB statuses mapped to 7 visible steps |

Demo data kept in the browser (localStorage, no real API): saved addresses, profile, courier slot/address/payment choice of an order.
No online payment is simulated: payment is "to the courier on delivery". The reviews on the home page are placeholders.
`i18n.py` holds the display labels (statuses, services, extras).
