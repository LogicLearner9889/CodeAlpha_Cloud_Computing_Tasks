import base64
import logging
import os
import re
import sys
import time

from cryptography.exceptions import InvalidTag
from flask import Flask, abort, jsonify, request
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from database import Database
from security import Vault, check_password, detect, hash_password

USER_OPS = ["notes:read", "notes:write"]
ADMIN_OPS = USER_OPS + ["audit:read"]


def create_app(url=None, master_key=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
    if os.getenv("TRUST_PROXY") == "1":
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)
    vault = Vault(master_key or os.getenv("MASTER_KEY"))
    db = Database(url or os.getenv("DATABASE_URL", "sqlite:///secure.db"))
    dummy = hash_password("no-such-user")

    def log(kind, detail=""):
        db.run("add_event", k=kind, ip=request.remote_addr or "?", d=detail[:200], at=time.time())

    def fields(*names):
        """Layer 1: validate and screen input before any query sees it."""
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            abort(400, "Send a JSON object.")
        values = []
        for name in names:
            value = data.get(name)
            if not isinstance(value, str) or not value.strip() or len(value) > 2000 or "\x00" in value:
                abort(400, f"{name} is required (text, up to 2000 characters).")
            # Passwords are only hashed, so any characters are allowed.
            rule = None if name == "password" else detect(value)
            if rule:
                log("injection", f"{rule} in field {name}")
                abort(403, "Request blocked: SQL injection pattern detected.")
            values.append(value)
        return values

    def require(operation):
        """Check the capability code: signature, expiry, revocation and permission."""
        code = request.headers.get("Authorization", "").removeprefix("Capability ")
        claims = vault.verify(code) if code else None
        rows = db.run("get_user", uid=claims["uid"]) if claims else []
        if not rows or rows[0]["version"] != claims["ver"]:
            abort(401, "Capability code is missing, expired or revoked. Log in again.")
        if operation not in claims["ops"]:
            log("denied", operation)
            abort(403, "Your capability code does not allow this.")
        return claims["uid"]

    @app.before_request
    def lockout():
        if request.path.startswith("/api/"):
            since = time.time() - 600
            if db.run("strikes", ip=request.remote_addr or "?", since=since)[0]["total"] >= 5:
                abort(429, "Too many suspicious requests. Try again in 10 minutes.")

    @app.after_request
    def headers(response):
        response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    def home():
        return app.send_static_file("index.html")

    @app.post("/api/register")
    def register():
        username, email, password = fields("username", "email", "password")
        if not re.fullmatch(r"\w{3,30}", username):
            abort(400, "Username: 3 to 30 letters, digits or underscore.")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            abort(400, "Email address is not valid.")
        if len(password) < 10:
            abort(400, "Password must have at least 10 characters.")
        index = vault.index(username)
        try:
            db.run("add_user", n=index, s=vault.seal(hash_password(password), "secret:" + index),
                   e=vault.seal(email, "email:" + index))
        except IntegrityError:
            abort(409, "That username is taken.")
        return jsonify(message="Account created. You can log in now."), 201

    @app.post("/api/login")
    def login():
        username, password = fields("username", "password")
        index = vault.index(username)
        rows = db.run("find_user", n=index)
        stored = vault.open(rows[0]["secret"], "secret:" + index) if rows else dummy
        if not check_password(password, stored) or not rows:
            log("bad_login")
            abort(401, "Wrong username or password.")
        user = rows[0]
        ops = ADMIN_OPS if user["role"] == "admin" else USER_OPS
        return jsonify(capability=vault.issue(user["id"], user["version"], ops))

    @app.post("/api/logout")
    def logout():
        db.run("revoke", uid=require("notes:read"))
        return jsonify(message="Logged out. Old codes no longer work.")

    @app.post("/api/notes")
    def add_note():
        uid = require("notes:write")
        (content,) = fields("content")
        db.run("add_note", uid=uid, c=vault.seal(content, f"note:{uid}"))
        return jsonify(message="Saved and encrypted."), 201

    @app.get("/api/notes")
    def my_notes():
        uid = require("notes:read")
        rows = db.run("my_notes", uid=uid)
        # Layer 2 leak check: never release a row that belongs to someone else.
        if any(r["owner"] != uid for r in rows):
            log("leak_blocked", f"user {uid}")
            abort(500, "Response withheld by the leak guard.")
        return jsonify(notes=[vault.open(r["content"], f"note:{uid}") for r in rows])

    @app.get("/api/audit")
    def audit():
        require("audit:read")
        return jsonify(events=db.run("events"))

    @app.errorhandler(HTTPException)
    def http_error(exc):
        return jsonify(error=exc.description), exc.code

    @app.errorhandler(InvalidTag)
    def tampered(exc):
        logging.error("Encrypted data failed its integrity check")
        return jsonify(error="Stored data failed its integrity check."), 500

    @app.errorhandler(SQLAlchemyError)
    def database_down(exc):
        logging.exception("Database error")
        return jsonify(error="The database is unavailable. Try again shortly."), 503

    @app.errorhandler(Exception)
    def unexpected(exc):
        logging.exception("Unexpected error")
        return jsonify(error="Something went wrong on the server."), 500

    app.db, app.vault = db, vault
    return app


if __name__ == "__main__":
    command = sys.argv[1:]
    if command == ["keygen"]:
        print(base64.urlsafe_b64encode(os.urandom(32)).decode())
    elif len(command) == 2 and command[0] == "make-admin":
        app = create_app()
        changed = app.db.run("make_admin", n=app.vault.index(command[1]))
        print("Done." if changed else "No such user.")
    else:
        create_app().run(port=int(os.getenv("PORT", "5000")))
