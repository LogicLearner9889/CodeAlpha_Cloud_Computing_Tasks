# Data Redundancy Removal System

![Animated flow: new data is validated, compared, classified and stored](assets/flow.svg)

A Flask application that checks every new entry against existing data and appends only unique, verified records to a cloud database.

## Classification

| Situation | Result | Action |
|---|---|---|
| No match | Unique | Saved |
| Same email (ignoring case and spaces) | Redundant | Rejected |
| Same phone and similar name | Redundant | Rejected |
| Same phone, different name | Possible false positive | Held for review |
| Similar name, different email and phone | Possible false positive | Held for review |

A reviewer chooses **Keep as unique** (confirmed false positive, saved) or **Discard as duplicate**.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py                    # open http://127.0.0.1:5000
pytest
```

## Cloud deployment

1. Create a PostgreSQL database (Azure, AWS RDS, Neon, Supabase or similar).
2. Set `DATABASE_URL=postgresql://user:password@host:5432/dbname?sslmode=require`.
3. Set `API_KEY` to a long random value. Without it, anyone who reaches the site can read and change data.
4. Start with `gunicorn "app:create_app()"` behind HTTPS.

Without `DATABASE_URL`, a local SQLite file is used.

## API

| Method and path | Body | Responses |
|---|---|---|
| POST /api/records | name, email, phone | 201 saved, 202 review, 409 redundant |
| POST /api/import | csv (text) | Summary with row errors |
| GET /api/overview | none | Latest records, reviews, counts |
| POST /api/reviews/{id} | approve (true or false) | 200 or 404 |

## Error handling

Invalid input returns 400, a wrong key 401, oversized requests 413, database failure 503, and unexpected errors 500 without exposing internal details. A unique database constraint stops the same email being saved twice, even by simultaneous requests.

## Files

`app.py` routes, `core.py` validation and matching, `database.py` tables, `templates/index.html` web page, `tests/` automated tests, `sample.csv` demo data.

## Limitations

* Phone numbers are matched on their last 10 digits, which suits Indian numbers.
* Fuzzy name matching compares records with the same first letter or phone, so a typo in the first letter can be missed.
* Simultaneous entries with different emails are not compared with each other.
