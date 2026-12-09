"""An HTTP test target with transactional call routing and SQLite storage."""

import json
import re
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class ApiError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message


class Telephony:
    def __init__(self, db_path):
        self.db_path = str(db_path)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        with self.connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS agents (
                    id TEXT PRIMARY KEY,
                    state TEXT NOT NULL CHECK(state IN ('available', 'busy')),
                    last_routed INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS calls (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    id TEXT NOT NULL UNIQUE,
                    caller TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('queued','ringing','active','ended')),
                    agent_id TEXT REFERENCES agents(id),
                    idempotency_key TEXT NOT NULL UNIQUE,
                    CHECK(status NOT IN ('ringing','active') OR agent_id IS NOT NULL)
                );
                CREATE UNIQUE INDEX IF NOT EXISTS one_live_call_per_agent
                    ON calls(agent_id) WHERE status IN ('ringing','active');
            """)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.db_path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def call(db, call_id):
        row = db.execute("SELECT * FROM calls WHERE id = ?", (call_id,)).fetchone()
        if row is None:
            raise ApiError(404, "Call not found")
        return dict(row)

    @staticmethod
    def dispatch(db):
        # Both selection and assignment run in the same write transaction.
        while True:
            agent = db.execute(
                "SELECT id FROM agents WHERE state='available' ORDER BY last_routed, id LIMIT 1"
            ).fetchone()
            call = db.execute(
                "SELECT id, seq FROM calls WHERE status='queued' ORDER BY seq LIMIT 1"
            ).fetchone()
            if agent is None or call is None:
                return
            db.execute(
                "UPDATE calls SET status='ringing', agent_id=? WHERE id=?",
                (agent["id"], call["id"]),
            )
            db.execute(
                "UPDATE agents SET state='busy', last_routed=? WHERE id=?",
                (call["seq"], agent["id"]),
            )

    def add_agent(self, payload):
        agent_id = payload.get("id")
        if not isinstance(agent_id, str) or not re.fullmatch(
            r"[a-zA-Z0-9_-]{1,40}", agent_id
        ):
            raise ApiError(
                400,
                "Agent ID must contain 1–40 letters, digits, underscores or hyphens",
            )
        with self.lock, self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM agents WHERE id=?", (agent_id,)).fetchone():
                raise ApiError(409, "Agent already exists")
            db.execute(
                "INSERT INTO agents(id,state) VALUES (?,'available')", (agent_id,)
            )
            self.dispatch(db)
            return dict(
                db.execute("SELECT * FROM agents WHERE id=?", (agent_id,)).fetchone()
            )

    def incoming(self, payload, key):
        caller = payload.get("caller")
        if not isinstance(caller, str) or not re.fullmatch(r"\+?[0-9]{7,15}", caller):
            raise ApiError(
                400, "Caller must contain 7–15 digits with an optional leading +"
            )
        if not key or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", key):
            raise ApiError(400, "A valid Idempotency-Key header is required")
        with self.lock, self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute(
                "SELECT * FROM calls WHERE idempotency_key=?", (key,)
            ).fetchone()
            if old:
                if old["caller"] != caller:
                    raise ApiError(
                        409, "Idempotency key reused with a different caller"
                    )
                return dict(old), False
            call_id = str(uuid.uuid4())
            db.execute(
                "INSERT INTO calls(id,caller,status,idempotency_key) VALUES (?,?,'queued',?)",
                (call_id, caller, key),
            )
            self.dispatch(db)
            return self.call(db, call_id), True

    def transition(self, call_id, action):
        with self.lock, self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            call = self.call(db, call_id)
            if action == "answer":
                if call["status"] not in ("ringing", "active"):
                    raise ApiError(409, "Only a ringing call can be answered")
                db.execute("UPDATE calls SET status='active' WHERE id=?", (call_id,))
            elif action == "end":
                if call["status"] == "ended":
                    return call  # A retried end must not free an agent serving the next call.
                db.execute("UPDATE calls SET status='ended' WHERE id=?", (call_id,))
                if call["status"] in ("ringing", "active"):
                    db.execute(
                        "UPDATE agents SET state='available' WHERE id=?",
                        (call["agent_id"],),
                    )
                self.dispatch(db)
            else:
                raise ApiError(404, "Unknown action")
            return self.call(db, call_id)

    def snapshot(self):
        with self.lock, self.connection() as db:
            return {
                "agents": [
                    dict(row) for row in db.execute("SELECT * FROM agents ORDER BY id")
                ],
                "calls": [
                    dict(row) for row in db.execute("SELECT * FROM calls ORDER BY seq")
                ],
            }


def create_server(db_path, port=0):
    service = Telephony(db_path)
    static_dir = Path(__file__).with_name("static")
    assets = {
        "/": ("index.html", "text/html"),
        "/static/app.js": ("app.js", "text/javascript"),
        "/static/styles.css": ("styles.css", "text/css"),
    }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def respond(self, status, value):
            body = json.dumps(value).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path in assets:
                filename, content_type = assets[self.path]
                body = (static_dir / filename).read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", content_type + "; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif self.path == "/api/health":
                self.respond(200, {"status": "ok"})
            elif self.path == "/api/state":
                self.respond(200, service.snapshot())
            else:
                self.respond(404, {"error": "Not found"})

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 0 or length > 16384:
                    raise ApiError(413, "Request body too large")
                if (
                    self.headers.get("Content-Type", "").split(";")[0].strip()
                    != "application/json"
                ):
                    raise ApiError(415, "Content-Type must be application/json")
                try:
                    payload = json.loads(self.rfile.read(length))
                except (ValueError, UnicodeDecodeError):
                    raise ApiError(400, "Invalid JSON")
                if not isinstance(payload, dict):
                    raise ApiError(400, "JSON body must be an object")
                if self.path == "/api/agents":
                    self.respond(201, service.add_agent(payload))
                elif self.path == "/api/calls":
                    call, created = service.incoming(
                        payload, self.headers.get("Idempotency-Key")
                    )
                    self.respond(201 if created else 200, call)
                else:
                    match = re.fullmatch(
                        r"/api/calls/([a-zA-Z0-9-]+)/(answer|end)", self.path
                    )
                    if not match:
                        raise ApiError(404, "Not found")
                    self.respond(200, service.transition(*match.groups()))
            except ApiError as error:
                self.respond(error.status, {"error": error.message})
            except ValueError:
                self.respond(400, {"error": "Invalid Content-Length"})

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    return server
