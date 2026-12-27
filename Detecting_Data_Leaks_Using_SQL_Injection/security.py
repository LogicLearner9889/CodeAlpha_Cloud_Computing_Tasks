"""Injection detector, AES-256-GCM vault, password hashing and capability codes."""
import base64
import hashlib
import hmac
import json
import os
import re
import time
import unicodedata
from urllib.parse import unquote

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

RULES = {
    "union select": r"\bunion\b.{0,40}\bselect\b",
    "quoted boolean": r"['\"]\s*\)*\s*\b(or|and)\b\s*\(*\s*['\"]?\w*['\"]?\s*(=|<|>|like\b)",
    "tautology": r"\b(or|and)\b\s+(\d+)\s*=\s*\2\b",
    "stacked query": r";\s*(drop|delete|insert|update|alter|create|truncate|exec)\b",
    "comment cut": r"['\"]\s*\)*\s*(--|#|/\*)",
    "time or file probe": r"\b(sleep|pg_sleep|benchmark|load_file)\s*\(|\bwaitfor\s+delay\b",
    "schema probe": r"\b(information_schema|sqlite_master|pg_catalog)\b",
}


def detect(value):
    """Return the name of the matched attack rule, or None."""
    text = unicodedata.normalize("NFKC", unquote(value)).casefold()
    for candidate in (text, re.sub(r"/\*.*?\*/", " ", text, flags=re.S)):
        candidate = " ".join(candidate.split())
        for name, pattern in RULES.items():
            if re.search(pattern, candidate):
                return name
    return None


class Vault:
    def __init__(self, master_key):
        try:
            key = base64.urlsafe_b64decode(master_key or "")
        except ValueError:
            key = b""
        if len(key) != 32:
            raise RuntimeError("MASTER_KEY must be a 32 byte base64 key. Run: python app.py keygen")
        derive = lambda label: hmac.new(key, label, hashlib.sha256).digest()
        self.cipher = AESGCM(derive(b"encrypt"))
        self.index_key, self.token_key = derive(b"index"), derive(b"token")

    def seal(self, text, context):
        nonce = os.urandom(12)
        return base64.b64encode(nonce + self.cipher.encrypt(nonce, text.encode(), context.encode())).decode()

    def open(self, blob, context):
        raw = base64.b64decode(blob)
        return self.cipher.decrypt(raw[:12], raw[12:], context.encode()).decode()

    def index(self, username):
        """Keyed fingerprint so a user can be found without storing the name in clear."""
        return hmac.new(self.index_key, username.casefold().encode(), hashlib.sha256).hexdigest()

    def issue(self, uid, version, operations, lifetime=900):
        claims = {"uid": uid, "ver": version, "ops": operations, "exp": int(time.time()) + lifetime}
        body = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode()
        return body + "." + hmac.new(self.token_key, body.encode(), hashlib.sha256).hexdigest()

    def verify(self, code):
        body, _, signature = code.partition(".")
        expected = hmac.new(self.token_key, body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature.encode(), expected.encode()):
            return None
        claims = json.loads(base64.urlsafe_b64decode(body))
        return claims if claims["exp"] > time.time() else None


def hash_password(password, salt=None):
    salt = salt or os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return salt.hex() + ":" + digest.hex()


def check_password(password, stored):
    salt = bytes.fromhex(stored.split(":")[0])
    return hmac.compare_digest(hash_password(password, salt), stored)
