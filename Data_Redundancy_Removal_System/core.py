"""Validation, classification and safe insertion."""
import re
import unicodedata
from difflib import SequenceMatcher

from sqlalchemy import delete, insert, or_, select
from sqlalchemy.exc import IntegrityError

from database import audit, records, reviews

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
SIMILAR = 0.85


class ValidationError(ValueError):
    pass


def clean(data):
    """Return a normalized record or raise ValidationError."""
    if not isinstance(data, dict):
        raise ValidationError("Each record must be an object.")
    values = {k: data.get(k) for k in ("name", "email", "phone")}
    for key, value in values.items():
        if not isinstance(value, str) or not value.strip():
            raise ValidationError(f"The {key} field is required and must be text.")
    name = " ".join(unicodedata.normalize("NFKC", values["name"]).split())
    email = values["email"].strip().lower()
    phone = values["phone"].strip()
    if len(name) < 2 or len(name) > 100:
        raise ValidationError("Name must be 2 to 100 characters.")
    if len(email) > 254 or not EMAIL.match(email):
        raise ValidationError("Email address is not valid.")
    if not re.fullmatch(r"\+?[\d\s().-]+", phone):
        raise ValidationError("Phone may contain only digits, spaces and + ( ) . -")
    digits = re.sub(r"\D", "", phone)
    if not 10 <= len(digits) <= 15:
        raise ValidationError("Phone must have 10 to 15 digits.")
    key = "".join(c for c in name.casefold() if unicodedata.category(c)[0] not in "PSZ")
    if not key:
        raise ValidationError("Name must contain letters.")
    # Last 10 digits, so +91 98765 43210 and 9876543210 match.
    return {"name": name, "email": email, "phone": digits[-10:], "name_key": key}


def classify(conn, row):
    """Return (status, reason, similarity score)."""
    for table in (records, reviews):
        if conn.execute(select(table.c.id).where(table.c.email == row["email"])).first():
            return "redundant", "This email already exists.", 1.0
    query = select(records.c.name_key, records.c.phone).where(or_(
        records.c.phone == row["phone"],
        records.c.name_key.startswith(row["name_key"][0], autoescape=True)))
    best, same_phone = 0.0, False
    for other in conn.execute(query):
        score = SequenceMatcher(None, row["name_key"], other.name_key).ratio()
        best = max(best, score)
        if other.phone == row["phone"]:
            if score >= SIMILAR:
                return "redundant", "Same phone number and a matching name.", score
            same_phone = True
    if same_phone:
        return "review", "Phone is shared with a different name.", best
    if best >= SIMILAR:
        return "review", "Name closely matches, but email and phone differ.", best
    return "unique", "No matching record found.", best


def log(conn, status, detail):
    conn.execute(insert(audit).values(status=status, detail=detail[:300]))


def submit(engine, data):
    row = clean(data)
    try:
        with engine.begin() as conn:
            status, reason, score = classify(conn, row)
            if status == "unique":
                conn.execute(insert(records).values(**row))
            elif status == "review":
                conn.execute(insert(reviews).values(**row, reason=reason, score=score))
            log(conn, status, f"{row['email']}: {reason}")
    except IntegrityError:
        # Another request saved the same email first. The unique constraint wins.
        status, reason, score = "redundant", "This email already exists.", 1.0
    return {"status": status, "reason": reason, "score": round(score, 2)}


def resolve(engine, review_id, approve):
    """approve=True: verified as a false positive, so append it."""
    with engine.begin() as conn:
        found = conn.execute(select(reviews).where(reviews.c.id == review_id)).first()
        if not found:
            return None
        removed = conn.execute(delete(reviews).where(reviews.c.id == review_id))
        if removed.rowcount != 1:
            return None
        status = "false_positive" if approve else "redundant"
        if approve:
            keys = ("name", "email", "phone", "name_key")
            conn.execute(insert(records).values(**{k: found._mapping[k] for k in keys}))
        log(conn, status, f"{found.email}: decided by reviewer")
    return {"status": status}
