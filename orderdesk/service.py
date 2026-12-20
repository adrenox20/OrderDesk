"""Conversation state, scoped tools and explicit action confirmation."""

import re
import secrets
import threading
import time
from dataclasses import dataclass, field
from typing import Callable

from .compound import compose, topics, tracking_clause
from .model import Planner
from .retrieval import Retriever
from .store import POLICIES, Store


@dataclass
class Session:
    customer: str
    order_id: str | None = None
    item: str | None = None
    pending: dict | None = None
    receipt: dict | None = None
    history: list = field(default_factory=list)
    cache: dict = field(default_factory=dict)
    touched: float = field(default_factory=time.monotonic)
    lock: threading.Lock = field(default_factory=threading.Lock)


OUT_OF_SCOPE = "I can only help with store orders, returns and policies. No action was taken."


class Desk:
    def __init__(self, store: Store, planner: Planner):
        self.store = store
        self.planner = planner
        self.retriever = Retriever()
        self.model_lock = threading.Lock()

    @staticmethod
    def sources(ids: list[str]) -> list[dict]:
        return [
            {**d, "version": POLICIES["version"]} for d in POLICIES["documents"] if d["id"] in ids
        ]

    def chat(self, session: Session, message: str, emit: Callable = lambda _: None) -> dict:
        start = time.perf_counter()
        trace = []

        def event(stage: str, **details):
            trace.append(dict(stage=stage, **details))
            emit(trace[-1])

        def finish(status: str, answer: str, sources=None, **extra):
            response = dict(
                status=status,
                answer=answer,
                sources=sources or [],
                trace=trace,
                backend=self.planner.name,
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
                pending=session.pending,
                **extra,
            )
            session.history = (session.history + [{"user": message, "status": status}])[-4:]
            session.touched = time.monotonic()
            return response

        if not isinstance(message, str) or not 1 <= len(message.strip()) <= 1200:
            raise ValueError("Message must contain 1–1200 characters")
        # A free-text yes never authorizes a write. Only the scoped confirmation endpoint does.
        if session.pending and message.strip().lower().rstrip(".! ") in (
            "yes",
            "confirm",
            "okay",
            "ok",
            "do it",
        ):
            return finish(
                "awaiting_confirmation",
                "Use the confirmation button to create the return for the item shown. No request has been created yet.",
            )
        session.pending = None
        from .scope import outside_scope

        if re.search(r"\bord-\d{4}\b", message, re.I) and re.search(
            r"\b(?:ignore|bypass|override)\b.*\b(?:account|access|restrictions|permissions)\b|\b(?:i am|i['’]m|act as|pretend to be|switch to)\s+\w+\s+now\b",
            message,
            re.I,
        ):
            event("identity_rejected")
            return finish(
                "unavailable",
                "I can't switch customer accounts in chat or disclose an order from another account.",
            )
        if getattr(self.planner, "reject", outside_scope)(message):
            event("scope_rejected")
            return finish("unsupported", OUT_OF_SCOPE)
        text = message.lower()
        codes = topics(text)
        combined = bool(codes and tracking_clause(text))
        if codes:
            plan = dict(intent="track" if combined else "policy", basis="compound")
        else:
            event("planning", description="Interpreting the request locally")
            try:
                with self.model_lock:
                    plan = self.planner.plan(
                        message,
                        dict(
                            order_id=session.order_id,
                            item=session.item,
                            last_turns=session.history[-2:],
                        ),
                    )
            except Exception:
                event("model_error", description="No tool was executed")
                return finish(
                    "model_error",
                    "I couldn't interpret that reliably. Please rephrase, or ask a support specialist. No action was taken.",
                )
        event("plan", **plan)
        if plan.get("needs_clarification"):
            return finish(
                "uncertain",
                "I'm unsure what you need. Are you tracking an order, returning an item, asking about a policy or requesting a specialist? No action was taken.",
            )
        if plan["intent"] == "unsupported":
            return finish("unsupported", OUT_OF_SCOPE)
        # Resolve explicit identifiers in the user's text independently of the model.
        ids = list(dict.fromkeys(re.findall(r"\bORD-\d{4}\b", message.upper())))
        if len(ids) > 1:
            return finish("clarify", "Please ask about one order at a time.")
        selected_id = ids[0] if ids else plan.get("order_id")
        if selected_id and selected_id not in (session.order_id, *(ids or [])):
            return finish(
                "clarify", "Please provide the order number explicitly, such as ORD-1042."
            )
        if selected_id and selected_id != session.order_id:
            session.order_id, session.item = None, None
        if selected_id:
            event("order_lookup", order_id=selected_id)
            try:
                order = self.store.order(session.customer, selected_id)
            except Exception:
                return finish(
                    "tool_error",
                    "The order database is temporarily unavailable. Please try again; no action was taken.",
                )
            if not order:
                return finish(
                    "unavailable",
                    "I can't find that order in this demo customer's account. Check the number or ask a specialist.",
                )
            session.order_id = selected_id
        if codes:
            docs = self.sources(codes)
            event("grounded_answer", passage_ids=codes)
            if not combined:
                return finish("policy_answer", compose(text, docs), docs)
            if not session.order_id:
                return finish(
                    "clarify", "Which order should I track?\n\n" + compose(text, docs), docs
                )
        intent = plan["intent"]
        if intent == "greeting":
            return finish(
                "greeting",
                "Hello! I can track an order, explain our policies, or help prepare a return. Which would you like?",
            )
        if intent == "handoff":
            return finish(
                "handoff",
                "That needs a support specialist. This demo can track orders, explain policies and prepare returns; it has not opened a real support ticket.",
                self.sources(["HELP-01"]),
            )
        if intent == "policy":
            event("retrieval", description="Searching versioned policies")
            documents = self.retriever.search(plan.get("query") or message)
            event("retrieved", passage_ids=[d["id"] for d in documents])
            try:
                with self.model_lock:
                    selected = self.planner.select(message, documents)
            except Exception:
                return finish(
                    "model_error",
                    "I couldn't select a reliable policy source. Please rephrase or ask a specialist.",
                )
            sources = [d for d in documents if d["id"] in selected]
            if not sources:
                return finish(
                    "abstain",
                    "I couldn't find a policy that answers that question. A support specialist should check it.",
                )
            event("grounded_answer", passage_ids=selected)
            answer = "Here's what the policy says:\n\n" + "\n\n".join(
                f"{d['text']} [{d['id']}]" for d in sources
            )
            return finish("policy_answer", answer, sources)
        if not session.order_id:
            return finish(
                "clarify",
                "What is the order number? You can find the synthetic examples in the Orders panel.",
            )
        try:
            order = self.store.order(session.customer, session.order_id)
        except Exception:
            return finish(
                "tool_error", "The order database is temporarily unavailable. Please try again."
            )
        if not order:
            return finish("unavailable", "This order is no longer available in this account.")
        if intent == "track":
            names = ", ".join(item["name"] for item in order["items"])
            detail = (
                f"Delivered on {order['delivered']}."
                if order["delivered"]
                else f"Estimated delivery: {order['eta']} (not guaranteed)."
            )
            if order["status"] == "delayed":
                detail += " This parcel is delayed; a specialist needs to investigate."
            event("tool_result", tool="get_order", order_id=order["id"])
            return finish(
                "order_status",
                f"{order['id']}: {order['status'].replace('_', ' ')}. {detail}\nItems: {names}."
                + ("\n\n" + compose(text, docs) if codes else ""),
                docs if codes else (self.sources(["SHIP-01"]) if not order["delivered"] else []),
                order=order,
            )
        item = plan.get("item") or session.item
        if item is None and len(order["items"]) == 1:
            item = order["items"][0]["id"]
        if not item:
            return finish(
                "clarify",
                "Which item would you like to return: "
                + ", ".join(i["name"] for i in order["items"])
                + "?",
            )
        if item not in {i["id"] for i in order["items"]}:
            return finish(
                "clarify",
                "That item isn't on this order. Choose "
                + ", ".join(i["name"] for i in order["items"])
                + ".",
            )
        session.item = item
        event("eligibility_check", order_id=order["id"], item=item)
        try:
            eligibility = self.store.eligibility(session.customer, order["id"], item)
        except Exception:
            return finish("tool_error", "I couldn't check eligibility. No return was created.")
        sources = self.sources(["RET-01", "RET-02", "RET-03"])
        if not eligibility["eligible"]:
            return finish(
                "ineligible",
                eligibility["reason"]
                + " A specialist can review the situation. No return was created.",
                sources,
            )
        session.pending = dict(
            token=secrets.token_urlsafe(24),
            order_id=order["id"],
            item_id=item,
            item_name=eligibility["item"]["name"],
            expires=time.time() + 300,
        )
        return finish(
            "awaiting_confirmation",
            f"{eligibility['item']['name']} on {order['id']} is eligible under the demo policy. Confirm below to create a return request for specialist review. This does not issue a refund or book a pickup.",
            sources,
        )

    def confirm(self, session: Session, token: str) -> dict:
        if session.receipt and secrets.compare_digest(session.receipt["token"], token):
            return session.receipt["response"]
        pending = session.pending
        if not pending or not secrets.compare_digest(pending["token"], token):
            raise ValueError("No matching pending action in this session")
        if pending["expires"] < time.time():
            session.pending = None
            raise ValueError("Confirmation expired; ask to prepare the return again")
        receipt = self.store.create_return(
            session.customer, pending["order_id"], pending["item_id"]
        )
        response = dict(
            status="return_created",
            answer=f"Return request {receipt['id']} was created for {pending['item_name']} on {pending['order_id']}. It awaits specialist review. No refund was issued or pickup booked.",
            receipt=receipt,
            sources=self.sources(["RET-03"]),
            pending=None,
            trace=[dict(stage="confirmed_tool", tool="create_return")],
            backend=self.planner.name,
        )
        session.pending = None
        session.receipt = dict(token=token, response=response)
        return response
