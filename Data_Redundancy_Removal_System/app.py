import csv
import hmac
import io
import logging
import os

from flask import Flask, jsonify, render_template, request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.exceptions import HTTPException

import core
from database import audit, make_engine, records, reviews

MAX_ROWS = 1000


def create_app(database_url=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024
    engine = make_engine(database_url)
    api_key = os.getenv("API_KEY")

    def error(message, code):
        return jsonify(error=message), code

    def body():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise core.ValidationError("Send a JSON object with Content-Type application/json.")
        return data

    @app.before_request
    def check_key():
        if api_key and request.path.startswith("/api/"):
            sent = request.headers.get("X-API-Key", "")
            if not hmac.compare_digest(sent.encode(), api_key.encode()):
                return error("Missing or wrong API key.", 401)

    @app.get("/")
    def home():
        return render_template("index.html")

    @app.post("/api/records")
    def add():
        result = core.submit(engine, body())
        codes = {"unique": 201, "review": 202, "redundant": 409}
        return jsonify(result), codes[result["status"]]

    @app.post("/api/import")
    def bulk():
        text = body().get("csv")
        if not isinstance(text, str):
            raise core.ValidationError("The csv field is required.")
        try:
            reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), strict=True)
            if not {"name", "email", "phone"} <= set(reader.fieldnames or []):
                raise core.ValidationError("CSV header must include name,email,phone.")
            rows = list(reader)
        except csv.Error as exc:
            raise core.ValidationError(f"CSV could not be read: {exc}")
        if len(rows) > MAX_ROWS:
            raise core.ValidationError(f"Import at most {MAX_ROWS} rows at a time.")
        summary = {"unique": 0, "review": 0, "redundant": 0, "errors": []}
        for number, row in enumerate(rows, start=2):
            try:
                summary[core.submit(engine, row)["status"]] += 1
            except core.ValidationError as exc:
                summary["errors"].append({"row": number, "error": str(exc)})
        return jsonify(summary)

    @app.get("/api/overview")
    def overview():
        with engine.connect() as conn:
            def latest(table):
                query = select(table).order_by(table.c.id.desc()).limit(100)
                return [{k: v for k, v in r._mapping.items()
                         if k not in ("name_key", "created_at")} for r in conn.execute(query)]
            counts = dict(conn.execute(
                select(audit.c.status, func.count()).group_by(audit.c.status)).all())
            return jsonify(records=latest(records), reviews=latest(reviews), counts=counts)

    @app.post("/api/reviews/<int:review_id>")
    def decide(review_id):
        approve = body().get("approve")
        if not isinstance(approve, bool):
            raise core.ValidationError("approve must be true or false.")
        result = core.resolve(engine, review_id, approve)
        return jsonify(result) if result else error("Review item not found.", 404)

    @app.errorhandler(core.ValidationError)
    def invalid(exc):
        return error(str(exc), 400)

    @app.errorhandler(IntegrityError)
    def conflict(exc):
        return error("This email is already stored.", 409)

    @app.errorhandler(SQLAlchemyError)
    def database_down(exc):
        logging.exception("Database error")
        return error("The database is unavailable. Try again shortly.", 503)

    @app.errorhandler(HTTPException)
    def http_error(exc):
        return error(exc.description, exc.code)

    @app.errorhandler(Exception)
    def unexpected(exc):
        logging.exception("Unexpected error")
        return error("Something went wrong on the server.", 500)

    return app


if __name__ == "__main__":
    create_app().run(port=int(os.getenv("PORT", "5000")))
