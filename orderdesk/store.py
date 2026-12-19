"""Scoped SQLite tools. Model output never becomes SQL or customer identity."""

import json
import sqlite3
import uuid
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICIES = json.loads((ROOT / "data/policies.json").read_text())
SEED = json.loads((ROOT / "data/orders.json").read_text())


class Store:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS orders (
                    id TEXT PRIMARY KEY, customer TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS returns (
                    id TEXT PRIMARY KEY, customer TEXT NOT NULL, order_id TEXT NOT NULL,
                    item_id TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(customer, order_id, item_id));
            """)
            for order in SEED["orders"]:
                db.execute(
                    "INSERT OR IGNORE INTO orders VALUES (?, ?, ?)",
                    (order["id"], order["customer_id"], json.dumps(order)),
                )

    def connect(self):
        return sqlite3.connect(self.path, timeout=3)

    def order(self, customer: str, order_id: str) -> dict | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT payload FROM orders WHERE id=? AND customer=?", (order_id, customer)
            ).fetchone()
        return json.loads(row[0]) if row else None

    def list_orders(self, customer: str) -> list[dict]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT payload FROM orders WHERE customer=? ORDER BY id", (customer,)
            ).fetchall()
        return [json.loads(row[0]) for row in rows]

    def eligibility(self, customer: str, order_id: str, item_id: str) -> dict:
        order = self.order(customer, order_id)
        if not order:
            return {"eligible": False, "reason": "Order unavailable for this customer."}
        item = next((i for i in order["items"] if i["id"] == item_id), None)
        if not item:
            return {"eligible": False, "reason": "Item is not on this order."}
        if order["status"] != "delivered":
            return {"eligible": False, "reason": "The item has not been delivered."}
        age = (date.fromisoformat(POLICIES["as_of"]) - date.fromisoformat(order["delivered"])).days
        if not 0 <= age <= POLICIES["return_days"]:
            return {"eligible": False, "reason": "The 30-day return window has passed."}
        if item["id"] == "earbuds" and item["condition"] != "unopened":
            return {"eligible": False, "reason": "Opened earbuds need specialist review."}
        return {
            "eligible": True,
            "reason": "Within the return window and condition rules.",
            "item": item,
            "days_since_delivery": age,
        }

    def create_return(self, customer: str, order_id: str, item_id: str) -> dict:
        # Re-check at commit time: a stale proposal is not authority.
        eligibility = self.eligibility(customer, order_id, item_id)
        if not eligibility["eligible"]:
            raise ValueError(eligibility["reason"])
        with self.connect() as db:
            db.execute(
                "INSERT OR IGNORE INTO returns(id,customer,order_id,item_id) VALUES(?,?,?,?)",
                ("RET-" + uuid.uuid4().hex[:10].upper(), customer, order_id, item_id),
            )
            row = db.execute(
                "SELECT id FROM returns WHERE customer=? AND order_id=? AND item_id=?",
                (customer, order_id, item_id),
            ).fetchone()
        return {
            "id": row[0],
            "order_id": order_id,
            "item_id": item_id,
            "status": "awaiting_specialist_review",
        }

    def returns(self, customer: str) -> list[dict]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT id,order_id,item_id FROM returns WHERE customer=?", (customer,)
            ).fetchall()
        return [dict(zip(("id", "order_id", "item_id"), row)) for row in rows]
