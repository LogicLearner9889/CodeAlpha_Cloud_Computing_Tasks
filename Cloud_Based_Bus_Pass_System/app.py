import logging
import os
import re
import secrets
import sys
from datetime import datetime, timedelta, timezone

import segno
from flask import Flask, abort, jsonify, request
from itsdangerous import BadSignature, Signer, URLSafeTimedSerializer
from sqlalchemy import func, insert, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

from database import bookings, make_engine, trips, users

IST = timezone(timedelta(hours=5, minutes=30))


def now():
    return datetime.now(IST).strftime("%Y-%m-%dT%H:%M")


def create_app(url=None, secret=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
    secret = secret or os.getenv("SECRET_KEY", "")
    if len(secret) < 32:
        raise RuntimeError("Set SECRET_KEY to at least 32 random characters.")
    engine = make_engine(url)
    sessions = URLSafeTimedSerializer(secret, salt="login")
    signer = Signer(secret, salt="pass")
    dummy = generate_password_hash("unused-password")

    def body(*names):
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            abort(400, "Send a JSON object.")
        for name in names:
            if not isinstance(data.get(name), str) or not 0 < len(data[name].strip()) <= 254:
                abort(400, f"{name} is required.")
        return [data[name].strip() for name in names], data

    def current_user(conn, staff=False):
        try:
            uid = sessions.loads(request.headers.get("Authorization", "")[7:], max_age=3600)
        except BadSignature:
            abort(401, "Please log in.")
        user = conn.execute(select(users).where(users.c.id == uid)).first()
        if not user:
            abort(401, "Please log in.")
        if staff and user.role != "staff":
            abort(403, "Only bus staff can do this.")
        return user

    def as_pass(row, name):
        signed = signer.sign(row.code).decode()
        return {"code": signed, "passenger": name, "seat": row.seat, "status": row.status,
                "price": row.price_paise / 100,
                "trip": f"{row.origin} to {row.destination}, {row.departs.replace('T', ' ')}",
                "qr": segno.make(signed).svg_data_uri(scale=4)}

    def my_passes(conn, user, *extra):
        query = (select(bookings, trips.c.origin, trips.c.destination, trips.c.departs)
                 .join(trips).where(bookings.c.user_id == user.id, *extra)
                 .order_by(bookings.c.id.desc()).limit(50))
        return [as_pass(r, user.name) for r in conn.execute(query)]

    @app.after_request
    def headers(response):
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:"
        response.headers["X-Content-Type-Options"] = "nosniff"
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    def home():
        return app.send_static_file("index.html")

    @app.get("/health")
    def health():
        with engine.connect() as conn:
            conn.execute(select(1))
        return jsonify(status="ok")

    @app.post("/api/register")
    def register():
        (name, email, password), _ = body("name", "email", "password")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            abort(400, "Email address is not valid.")
        if len(password) < 10 or len(name) > 80:
            abort(400, "Use a password of 10+ characters and a name up to 80.")
        try:
            with engine.begin() as conn:
                conn.execute(insert(users).values(name=name, email=email.lower(),
                             password=generate_password_hash(password)))
        except IntegrityError:
            abort(409, "This email is already registered.")
        return jsonify(message="Registered. Now log in."), 201

    @app.post("/api/login")
    def login():
        (email, password), _ = body("email", "password")
        with engine.connect() as conn:
            user = conn.execute(select(users).where(users.c.email == email.lower())).first()
        if not check_password_hash(user.password if user else dummy, password) or not user:
            abort(401, "Wrong email or password.")
        return jsonify(token=sessions.dumps(user.id))

    @app.get("/api/trips")
    def list_trips():
        with engine.connect() as conn:
            query = (select(trips, func.count(bookings.c.id).label("sold"))
                     .outerjoin(bookings).where(trips.c.departs > now())
                     .group_by(trips.c.id).order_by(trips.c.departs).limit(100))
            return jsonify(trips=[{
                "id": r.id, "route": f"{r.origin} to {r.destination}", "departs": r.departs,
                "fare": r.fare_paise / 100, "left": r.seats - r.sold} for r in conn.execute(query)])

    @app.post("/api/bookings")
    def book():
        (request_id,), data = body("request_id")
        trip_id = data.get("trip_id")
        if type(trip_id) is not int or not 0 < trip_id < 2**31 or len(request_id) > 64:
            abort(400, "A valid trip_id and request_id are required.")
        for _ in range(5):  # retry if another rider takes the same seat first
            try:
                with engine.begin() as conn:
                    user = current_user(conn)
                    same = my_passes(conn, user, bookings.c.request_id == request_id)
                    if same:
                        return jsonify(same[0])  # a repeated click never books twice
                    trip = conn.execute(select(trips).where(trips.c.id == trip_id)).first()
                    if not trip or trip.departs <= now():
                        abort(404, "This trip is not open for booking.")
                    taken = set(conn.execute(select(bookings.c.seat)
                                .where(bookings.c.trip_id == trip_id)).scalars())
                    free = [s for s in range(1, trip.seats + 1) if s not in taken]
                    if not free:
                        abort(409, "This bus is full.")
                    conn.execute(insert(bookings).values(
                        code=secrets.token_hex(16), user_id=user.id, trip_id=trip_id,
                        seat=secrets.choice(free), price_paise=trip.fare_paise,
                        request_id=request_id))
                    made = my_passes(conn, user, bookings.c.request_id == request_id)[0]
                return jsonify(made), 201
            except IntegrityError:
                continue
        abort(503, "Many people are booking this bus. Please try again.")

    @app.get("/api/passes")
    def passes():
        with engine.connect() as conn:
            return jsonify(passes=my_passes(conn, current_user(conn)))

    @app.post("/api/verify")
    def verify():
        data = request.get_json(silent=True)
        signed = data.get("code") if isinstance(data, dict) else None
        with engine.begin() as conn:
            current_user(conn, staff=True)
            try:
                code = signer.unsign(str(signed)).decode()
            except BadSignature:
                abort(400, "Fake or damaged pass.")
            used = conn.execute(update(bookings).where(
                bookings.c.code == code, bookings.c.status == "booked",
                bookings.c.trip_id.in_(select(trips.c.id).where(
                    trips.c.departs.startswith(now()[:10])))).values(status="used"))
            if used.rowcount != 1:
                abort(409, "Pass already used, unknown, or not for today.")
            row = conn.execute(select(users.c.name, bookings.c.seat).select_from(
                bookings.join(users)).where(bookings.c.code == code)).first()
        return jsonify(message=f"Valid. {row.name}, seat {row.seat}. Check photo ID.")

    @app.errorhandler(HTTPException)
    def http_error(exc):
        return jsonify(error=exc.description), exc.code

    @app.errorhandler(SQLAlchemyError)
    def database_down(exc):
        logging.exception("Database error")
        return jsonify(error="Service is busy. Please try again."), 503

    @app.errorhandler(Exception)
    def unexpected(exc):
        logging.exception("Unexpected error")
        return jsonify(error="Something went wrong on the server."), 500

    app.engine = engine
    return app


def seed(engine):
    with engine.begin() as conn:
        if conn.execute(select(trips.c.id).where(trips.c.departs > now())).first():
            return
        for day in range(1, 8):
            date = (datetime.now(IST) + timedelta(days=day)).strftime("%Y-%m-%d")
            for start, end, time, fare in (("Kolkata", "Siliguri", "20:00", 85000),
                                           ("Kolkata", "Durgapur", "07:30", 22000)):
                conn.execute(insert(trips).values(origin=start, destination=end,
                             departs=f"{date}T{time}", fare_paise=fare, seats=40))


if __name__ == "__main__":
    if sys.argv[1:] == ["seed"]:
        seed(create_app().engine)
    elif len(sys.argv) == 3 and sys.argv[1] == "make-staff":
        with create_app().engine.begin() as conn:
            done = conn.execute(update(users).where(users.c.email == sys.argv[2].lower())
                                .values(role="staff")).rowcount
        print("Done." if done else "No such user.")
    else:
        create_app().run(port=int(os.getenv("PORT", "5000")))
