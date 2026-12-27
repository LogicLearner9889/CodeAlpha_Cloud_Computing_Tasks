# Task 3: Cloud-Based Bus Pass System

![Animated bus passing under the system flow](assets/flow.svg)

Online bus booking with digital QR passes, built to scale on Google Cloud Run.

## Problems solved

| Problem | Solution |
|---|---|
| Lost tickets | Passes are stored in the account and can be opened again after login. |
| Theft and copying | Signed code, passenger name for ID check, and each pass works once on its travel date. |
| Wrong pricing | The server takes the fare from the database and ignores any price sent by the browser. |
| Double booking | A unique database rule per trip and seat. |
| Repeated clicks | A request ID returns the same booking. |
| High traffic | Stateless app that Cloud Run scales from 1 to 20 instances. |

## Run locally

```bash
pip install -r requirements.txt
export SECRET_KEY="replace-with-32-or-more-random-characters"
python app.py seed
python app.py                       # http://127.0.0.1:5000
pytest
python loadtest.py http://127.0.0.1:5000
```

PowerShell uses `$env:SECRET_KEY="..."`. After registering a staff account, run `python app.py make-staff their@email.com`.

## Deploy to the cloud

1. Create a PostgreSQL database and copy its connection address.
2. In Google Secret Manager create `bus-secret` (a long random value) and `bus-db` (the address), and give the Cloud Run service account access to both.
3. From your computer, with `DATABASE_URL` and `SECRET_KEY` set to the same values, run `python app.py seed` once.
4. Run `sh deploy.sh`.
5. Check `/health`, then run the load test against your cloud address.

The settings allow about 100 database connections at full scale. Check your database limit.

## API

POST `/api/register`, `/api/login`, `/api/bookings`, `/api/verify`; GET `/api/trips`, `/api/passes`, `/health`.

## Not included yet

Online payment, cancellation and refunds, login rate limiting, and QR camera scanning (staff paste or scan the code into the box). Add payment and rate limiting before real public use.
