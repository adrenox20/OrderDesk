"""Local-only HTTP UI and NDJSON progress stream. No paid services."""

import argparse
import json
import mimetypes
import platform
import secrets
import threading
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .model import MLXPlanner, RulesPlanner
from .service import Desk, Session
from .store import POLICIES, ROOT, SEED, Store


class App:
    def __init__(self, desk: Desk):
        self.desk = desk
        self.sessions: dict[str, Session] = {}
        self.lock = threading.Lock()
        self.capacity = threading.BoundedSemaphore(2)

    def new_session(self, customer: str) -> str:
        if customer not in {c["id"] for c in SEED["customers"]}:
            raise ValueError("Unknown demo profile")
        with self.lock:
            now = time.monotonic()
            self.sessions = {k: v for k, v in self.sessions.items() if now - v.touched < 3600}
            if len(self.sessions) >= 128:
                raise ValueError("Session limit reached; restart the demo server")
            token = secrets.token_urlsafe(32)
            self.sessions[token] = Session(customer)
        return token


def handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass  # Chat text and session tokens are not logged.

        def send_headers(self, code: int, kind="application/json", cookie=None):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; frame-ancestors 'none'",
            )
            self.send_header("Connection", "close")
            if cookie:
                self.send_header(
                    "Set-Cookie", f"orderdesk={cookie}; HttpOnly; SameSite=Strict; Path=/"
                )
            self.end_headers()
            self.close_connection = True

        def json(self, code: int, data, cookie=None):
            self.send_headers(code, cookie=cookie)
            self.wfile.write(json.dumps(data).encode())

        def session(self):
            cookie = SimpleCookie(self.headers_in.get("Cookie", ""))
            token = cookie.get("orderdesk")
            with app.lock:
                session = app.sessions.get(token.value if token else "")
            if not session or time.monotonic() - session.touched > 3600:
                raise PermissionError("Choose a demo profile to start")
            session.touched = time.monotonic()
            return session

        def allowed_origin(self):
            host = self.headers_in.get("Host", "")
            port = self.server.server_port
            if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
                return False
            origin = self.headers_in.get("Origin")
            return origin is None or origin == f"http://{host}"

        def do_GET(self):
            self.headers_in = self.headers
            try:
                if not self.allowed_origin():
                    return self.json(403, {"error": "Local origin required"})
                if self.path == "/api/health":
                    return self.json(
                        200,
                        dict(
                            backend=app.desk.planner.name,
                            model_ready=True,
                            as_of=POLICIES["as_of"],
                            synthetic=True,
                        ),
                    )
                if self.path == "/api/bootstrap":
                    return self.json(
                        200,
                        dict(
                            customers=SEED["customers"],
                            policies=POLICIES,
                            backend=app.desk.planner.name,
                        ),
                    )
                if self.path == "/api/orders":
                    session = self.session()
                    return self.json(
                        200,
                        dict(
                            orders=app.desk.store.list_orders(session.customer),
                            returns=app.desk.store.returns(session.customer),
                        ),
                    )
                if self.path == "/api/benchmark":
                    from .benchmark import summary

                    return self.json(200, summary())
                if self.path == "/api/intent":
                    return self.json(
                        200,
                        [
                            json.loads(p.read_text())
                            for p in sorted((ROOT / "artifacts").glob("intent-*.json"))
                        ],
                    )
                if self.path == "/api/demo":
                    demo = ROOT / "artifacts/demo.json"
                    return self.json(200, json.loads(demo.read_text()) if demo.exists() else [])
                if self.path == "/api/evaluations":
                    records = []
                    for file in sorted((ROOT / "artifacts").glob("eval-*.json")):
                        records.append(dict(json.loads(file.read_text()), label=file.stem))
                    return self.json(200, records)
                files = {
                    "/": "index.html",
                    "/app.js": "app.js",
                    "/lab.js": "lab.js",
                    "/styles.css": "styles.css",
                }
                if self.path.split("?")[0] in files:
                    file = ROOT / "web" / files[self.path.split("?")[0]]
                    self.send_headers(200, mimetypes.guess_type(file)[0] or "text/plain")
                    return self.wfile.write(file.read_bytes())
                return self.json(404, {"error": "Not found"})
            except PermissionError as error:
                return self.json(401, {"error": str(error)})

        def do_POST(self):
            self.headers_in = self.headers
            if not self.allowed_origin():
                return self.json(403, {"error": "Local origin required"})
            try:
                length = int(self.headers_in.get("Content-Length", 0))
                if not 0 < length <= 8192:
                    raise ValueError("Body must contain 1–8192 bytes")
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    raise ValueError("Expected JSON object")
                if self.path == "/api/session":
                    token = app.new_session(data.get("customer", "alice"))
                    return self.json(200, {"customer": data.get("customer", "alice")}, cookie=token)
                session = self.session()
                if self.path == "/api/smoke":
                    from .evaluation import run

                    if not app.capacity.acquire(blocking=False):
                        return self.json(429, {"error": "Server busy"})
                    try:
                        with app.desk.model_lock:
                            return self.json(200, run(app.desk.planner, "smoke"))
                    finally:
                        app.capacity.release()
                if self.path not in ("/api/chat", "/api/confirm", "/api/cancel"):
                    return self.json(404, {"error": "Not found"})
                if not session.lock.acquire(blocking=False):
                    return self.json(409, {"error": "A turn is already running in this session"})
                try:
                    if self.path == "/api/cancel":
                        session.pending = None
                        return self.json(
                            200,
                            {
                                "status": "cancelled",
                                "answer": "Pending return discarded. Nothing was created.",
                            },
                        )
                    if self.path == "/api/confirm":
                        token = data.get("token", "")
                        if not isinstance(token, str) or len(token) > 128:
                            raise ValueError("Invalid confirmation token")
                        return self.json(200, app.desk.confirm(session, token))
                    message = data.get("message")
                    key = data.get("request_id")
                    if not isinstance(key, str) or not 1 <= len(key) <= 80:
                        raise ValueError("request_id is required")
                    if not isinstance(message, str) or not 1 <= len(message.strip()) <= 1200:
                        raise ValueError("Message must contain 1–1200 characters")
                    if key in session.cache:
                        previous_message, response = session.cache[key]
                        if previous_message != message:
                            raise ValueError("request_id already used for a different message")
                        self.send_headers(200, "application/x-ndjson")
                        return self.wfile.write(
                            (json.dumps(dict(type="result", **response)) + "\n").encode()
                        )
                    if not app.capacity.acquire(blocking=False):
                        return self.json(429, {"error": "Local model is busy. Try again shortly."})
                    try:
                        self.send_headers(200, "application/x-ndjson")

                        def emit(event):
                            self.wfile.write(
                                (json.dumps(dict(type="progress", **event)) + "\n").encode()
                            )
                            self.wfile.flush()

                        response = app.desk.chat(session, message, emit)
                        session.cache[key] = (message, response)
                        if len(session.cache) > 32:
                            del session.cache[next(iter(session.cache))]
                        self.wfile.write(
                            (json.dumps(dict(type="result", **response)) + "\n").encode()
                        )
                    finally:
                        app.capacity.release()
                finally:
                    session.lock.release()
            except PermissionError as error:
                self.json(401, {"error": str(error)})
            except (ValueError, TypeError) as error:
                self.json(400, {"error": str(error)})
            except (BrokenPipeError, ConnectionResetError):
                pass

    return Handler


class LocalWorker:
    def __init__(self, adapter=False, factory=None):
        from concurrent.futures import ThreadPoolExecutor

        self.pool = ThreadPoolExecutor(max_workers=1)
        self.model = self.pool.submit(factory or (lambda: MLXPlanner(adapter))).result()
        if hasattr(self.model, "reject"):
            self.reject = self.model.reject
        self.name = self.model.name

    def plan(self, message, state):
        return self.pool.submit(self.model.plan, message, state).result()

    def select(self, query, documents):
        return self.model.select(query, documents)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--backend",
        choices=["v6-mlx", "v6", "v5", "v4", "peft", "mlx", "rules", "lora"],
        default="v6-mlx"
        if platform.system() == "Darwin" and platform.machine() == "arm64"
        else "v6",
    )
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--db", type=Path, default=ROOT / ".runtime/orders.sqlite")
    args = parser.parse_args()
    if args.backend == "v6-mlx":
        from .mac_v6 import MacV6Planner

        planner = LocalWorker(factory=MacV6Planner)
    elif args.backend == "v6":
        from .v6 import V6Planner

        planner = V6Planner()
    elif args.backend == "v5":
        from .v5 import V5Planner

        planner = V5Planner()
    elif args.backend == "v4":
        from .v4 import V4Planner

        planner = V4Planner()
    elif args.backend == "peft":
        from .v3 import V3Planner

        planner = V3Planner()
    else:
        planner = LocalWorker(args.backend == "lora") if args.backend != "rules" else RulesPlanner()
    app = App(Desk(Store(args.db), planner))
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler(app))
    server.daemon_threads = True
    print(f"OrderDesk at http://127.0.0.1:{server.server_port} · {planner.name}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
