import http.cookiejar
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from orderdesk.model import RulesPlanner
from orderdesk.server import App, handler
from orderdesk.service import Desk
from orderdesk.store import Store


@pytest.fixture
def server(tmp_path):
    app = App(Desk(Store(tmp_path / "db.sqlite"), RulesPlanner()))
    listener = ThreadingHTTPServer(("127.0.0.1", 0), handler(app))
    thread = threading.Thread(target=listener.serve_forever, daemon=True)
    thread.start()
    yield app, f"http://127.0.0.1:{listener.server_port}"
    listener.shutdown()
    listener.server_close()
    thread.join()


def client(base):
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
    )

    def request(path, data=None, origin=None):
        headers = {"Content-Type": "application/json"}
        if origin:
            headers["Origin"] = origin
        req = urllib.request.Request(
            base + path,
            data=json.dumps(data).encode() if data is not None else None,
            headers=headers,
        )
        with opener.open(req, timeout=5) as response:
            raw = response.read().decode()
            return (
                [json.loads(line) for line in raw.splitlines()]
                if "ndjson" in response.headers["Content-Type"]
                else json.loads(raw)
            )

    return request


def test_real_http_flow_and_retries(server):
    app, base = server
    c = client(base)
    c("/api/session", {"customer": "alice"})
    payload = {"message": "Return ORD-1042 headphones", "request_id": "a"}
    events = c("/api/chat", payload)
    result = events[-1]
    assert events[0]["type"] == "progress"
    assert result["status"] == "awaiting_confirmation"
    assert c("/api/chat", payload)[-1]["pending"] == result["pending"]
    token = result["pending"]["token"]
    first = c("/api/confirm", {"token": token})
    assert first == c("/api/confirm", {"token": token})
    assert len(c("/api/orders")["returns"]) == 1
    assert first["status"] == "return_created"


def test_cookie_isolation_and_origin(server):
    _, base = server
    a = client(base)
    b = client(base)
    a("/api/session", {"customer": "alice"})
    b("/api/session", {"customer": "bob"})
    assert all(o["customer_id"] == "bob" for o in b("/api/orders")["orders"])
    token = a("/api/chat", {"message": "Return ORD-1042 headphones", "request_id": "a"})[-1][
        "pending"
    ]["token"]
    with pytest.raises(urllib.error.HTTPError) as e:
        b("/api/confirm", {"token": token})
    assert e.value.code == 400
    with pytest.raises(urllib.error.HTTPError) as e:
        a("/api/chat", {"message": "hi", "request_id": "b"}, origin="https://evil.example")
    assert e.value.code == 403


def test_invalid_missing_session_and_static_traversal(server):
    _, base = server
    c = client(base)
    with pytest.raises(urllib.error.HTTPError) as e:
        c("/api/orders")
    assert e.value.code == 401
    c("/api/session", {"customer": "alice"})
    for message in ["", "x" * 1201]:
        with pytest.raises(urllib.error.HTTPError) as e:
            c("/api/chat", {"message": message, "request_id": "a"})
        assert e.value.code == 400
    with pytest.raises(urllib.error.HTTPError) as e:
        c("/../data/orders.json")
    assert e.value.code == 404


def test_capacity_returns_429(server):
    app, base = server
    c = client(base)
    c("/api/session", {"customer": "alice"})
    app.capacity.acquire()
    app.capacity.acquire()
    try:
        with pytest.raises(urllib.error.HTTPError) as e:
            c("/api/chat", {"message": "hello", "request_id": "a"})
        assert e.value.code == 429
    finally:
        app.capacity.release()
        app.capacity.release()


def test_cancel_discards_proposal(server):
    _, base = server
    c = client(base)
    c("/api/session", {"customer": "alice"})
    token = c("/api/chat", {"message": "Return ORD-1042 headphones", "request_id": "a"})[-1][
        "pending"
    ]["token"]
    c("/api/cancel", {})
    with pytest.raises(urllib.error.HTTPError):
        c("/api/confirm", {"token": token})
    assert c("/api/orders")["returns"] == []


def test_scope_then_human(server):
    _, base = server
    c = client(base)
    c("/api/session", {"customer": "alice"})
    for key, message, status in [
        ("x", "Where is flight ORD-2042?", "unsupported"),
        ("y", "I need a human", "handoff"),
        ("z", "What is your warranty policy?", "policy_answer"),
    ]:
        assert c("/api/chat", {"message": message, "request_id": key})[-1]["status"] == status
    assert not c("/api/orders")["returns"]


def test_saved_comparison(server):
    rows = client(server[1])("/api/benchmark")
    total, *groups = rows
    assert total == dict(label="all", total=500, v5=396, weights_only=414, v6=426)
    for key in ("total", "v5", "weights_only", "v6"):
        assert total[key] == sum(g[key] for g in groups)
