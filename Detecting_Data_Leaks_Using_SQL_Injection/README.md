# Task 2: Detecting Data Leaks Using SQL Injection

![Animated flow of a request through the security layers](assets/flow.svg)

A lightweight cloud application that detects SQL injection attempts and protects stored data.

## Security design

| Protection | How it works |
|---|---|
| Layer 1: screening | Input is normalised and checked for attack patterns. Matches are blocked and logged. |
| Layer 2: bound queries | Only the fixed statements in `database.py` can run, with values sent as parameters. |
| Capability codes | Signed, 15 minute codes list what the holder may do. Logout revokes them. |
| AES-256-GCM | Password hashes, emails and notes are encrypted. Tampering is detected. |
| Passwords | Hashed with scrypt, then encrypted. |
| Leak guard | A response containing another user's row is withheld. |
| Lockout | 5 injection attempts or failed logins from one IP in 10 minutes. |

Users never send SQL. The capability code decides which server operation, and therefore which prepared statement, they may use.

## Run

```bash
pip install -r requirements.txt
python app.py keygen
export MASTER_KEY="paste-the-key"      # PowerShell: $env:MASTER_KEY="..."
python app.py                          # http://127.0.0.1:5000
pytest
```

To see the security log: register, run `python app.py make-admin yourname` with the same settings, then log in again.

## Deploy

Use the Dockerfile on Azure App Service, Render, Railway or any container host. Set `MASTER_KEY`, `DATABASE_URL` (PostgreSQL) and `TRUST_PROXY=1` when exactly one trusted proxy is in front. Serve over HTTPS only. Keep `MASTER_KEY` in a secrets manager and back it up: losing it makes the data unreadable.

## API

| Request | Purpose |
|---|---|
| POST /api/register, /api/login, /api/logout | Accounts and capability codes |
| GET, POST /api/notes | Read and save encrypted notes |
| GET /api/audit | Security log, admin only |

## Error handling

400 invalid input, 401 bad login or code, 403 blocked or not allowed, 409 duplicate user, 413 too large, 429 locked out, 503 database unavailable, 500 other errors without internal details.

## Limitations

* Pattern detection can miss new attacks or block unusual normal text. Bound queries are the main protection.
* The leak guard is a backup check, not a full data loss prevention system.
* The lockout is per IP, so people sharing a network share it.
