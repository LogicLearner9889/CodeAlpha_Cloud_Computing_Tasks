"""Schema and the only SQL the application can ever run."""
from sqlalchemy import Column, Float, Integer, MetaData, String, Table, Text, create_engine, text

meta = MetaData()
Table("users", meta, Column("id", Integer, primary_key=True),
      Column("name_index", String(64), unique=True, nullable=False),
      Column("secret", Text, nullable=False), Column("email", Text, nullable=False),
      Column("role", String(10), nullable=False), Column("version", Integer, nullable=False))
Table("notes", meta, Column("id", Integer, primary_key=True),
      Column("owner", Integer, nullable=False, index=True), Column("content", Text, nullable=False))
Table("events", meta, Column("id", Integer, primary_key=True),
      Column("kind", String(30), nullable=False), Column("ip", String(60), nullable=False),
      Column("detail", String(200)), Column("at", Float, nullable=False))

# Values are always bound parameters. Clients can never send SQL text.
QUERIES = {
    "add_user": "INSERT INTO users(name_index,secret,email,role,version) VALUES(:n,:s,:e,'user',1)",
    "find_user": "SELECT * FROM users WHERE name_index=:n",
    "get_user": "SELECT * FROM users WHERE id=:uid",
    "revoke": "UPDATE users SET version=version+1 WHERE id=:uid",
    "make_admin": "UPDATE users SET role='admin', version=version+1 WHERE name_index=:n",
    "add_note": "INSERT INTO notes(owner,content) VALUES(:uid,:c)",
    "my_notes": "SELECT id,owner,content FROM notes WHERE owner=:uid ORDER BY id DESC LIMIT 100",
    "add_event": "INSERT INTO events(kind,ip,detail,at) VALUES(:k,:ip,:d,:at)",
    "strikes": "SELECT COUNT(*) AS total FROM events WHERE ip=:ip AND at>:since "
               "AND kind IN ('injection','bad_login')",
    "events": "SELECT kind,ip,detail,at FROM events ORDER BY id DESC LIMIT 100",
}


class Database:
    def __init__(self, url):
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                url = "postgresql+psycopg://" + url[len(prefix):]
        self.engine = create_engine(url, pool_pre_ping=True)
        meta.create_all(self.engine)

    def run(self, name, **params):
        with self.engine.begin() as conn:
            result = conn.execute(text(QUERIES[name]), params)
            return [dict(r._mapping) for r in result] if result.returns_rows else result.rowcount
