"""
Architectural decision: Tools are pure functions that read from JSON files
rather than a DB because this makes them trivially testable and portable —
the same pattern used in production where tools hit real APIs. Each function
returns a plain dict so the agent can serialize it back to the LLM without
any extra transformation layer.
"""

import json
import os
import uuid
import random
from datetime import datetime
from typing import Any

import config

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _load(path: str) -> Any:
    """Load a JSON file; return [] or {} if file doesn't exist."""
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(path: str, data: Any) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Tool 1: get_order_status
# ---------------------------------------------------------------------------

def get_order_status(order_id: str) -> dict:
    """
    Look up an order by ID and return its current status plus ETA.

    Returns a concise dict so the LLM can summarize it naturally without
    exposing raw internal fields like customer_id.
    """
    orders: list[dict] = _load(config.ORDERS_FILE)
    customers: list[dict] = _load(config.CUSTOMERS_FILE)

    order = next((o for o in orders if o["id"] == order_id), None)
    if order is None:
        return {
            "error": True,
            "message": f"Order '{order_id}' not found. Please verify the order ID.",
        }

    customer = next(
        (c for c in customers if c["id"] == order["customer_id"]), {}
    )

    return {
        "order_id": order["id"],
        "product": order["product"],
        "status": order["status"],
        "location": order.get("location") or "N/A",
        "eta": order.get("eta") or "N/A",
        "tracking_number": order.get("tracking_number", "N/A"),
        "value": order.get("value"),
        "customer_name": customer.get("name", "Unknown"),
        "created_at": order.get("created_at"),
    }


# ---------------------------------------------------------------------------
# Tool 2: search_faq
# ---------------------------------------------------------------------------

def search_faq(query: str) -> dict:
    """
    Keyword search over FAQ entries.

    Returns the single best match by counting how many of the entry's
    keywords appear in the lowercased query. Confidence is the fraction of
    matched keywords, capped at 1.0, so callers can decide whether the answer
    is worth surfacing (threshold ≥ 0.2 is a good rule of thumb).
    """
    faq: list[dict] = _load(config.FAQ_FILE)
    if not faq:
        return {
            "answer": "I don't have FAQ data available right now.",
            "category": "unknown",
            "confidence": 0.0,
        }

    query_lower = query.lower()
    best_entry = None
    best_score = 0

    for entry in faq:
        keywords = entry.get("keywords", [])
        matched = sum(1 for kw in keywords if kw.lower() in query_lower)
        # Also check if query words appear in the question text
        question_words = entry.get("question", "").lower().split()
        query_words = query_lower.split()
        question_overlap = sum(1 for w in query_words if w in question_words)
        score = matched + question_overlap * 0.5
        if score > best_score:
            best_score = score
            best_entry = entry

    if best_entry is None or best_score == 0:
        return {
            "answer": "I couldn't find a specific answer for that question. Let me connect you with a specialist.",
            "category": "unknown",
            "confidence": 0.0,
        }

    max_possible = len(best_entry.get("keywords", [])) + len(query.split()) * 0.5
    confidence = min(round(best_score / max(max_possible, 1), 2), 1.0)

    return {
        "faq_id": best_entry["id"],
        "question": best_entry["question"],
        "answer": best_entry["answer"],
        "category": best_entry["category"],
        "confidence": confidence,
    }


# ---------------------------------------------------------------------------
# Tool 3: check_account_status
# ---------------------------------------------------------------------------

def check_account_status(customer_id: str) -> dict:
    """
    Retrieve account health for a given customer ID.

    has_billing_issue is derived from account_status=='suspended' OR
    open_tickets>3, which gives the agent a simple boolean to act on
    rather than forcing it to interpret raw fields.
    """
    customers: list[dict] = _load(config.CUSTOMERS_FILE)
    customer = next((c for c in customers if c["id"] == customer_id), None)

    if customer is None:
        return {
            "error": True,
            "message": f"Customer '{customer_id}' not found.",
        }

    has_billing_issue = (
        customer["account_status"] == "suspended"
        or customer["open_tickets"] > 3
    )

    return {
        "customer_id": customer["id"],
        "name": customer["name"],
        "email": customer["email"],
        "plan": customer["plan"],
        "account_status": customer["account_status"],
        "open_tickets": customer["open_tickets"],
        "lifetime_value": customer["lifetime_value"],
        "has_billing_issue": has_billing_issue,
    }


# ---------------------------------------------------------------------------
# Tool 4: log_ticket
# ---------------------------------------------------------------------------

AGENT_NAMES = [
    "Alex", "Jordan", "Sam", "Taylor", "Morgan",
    "Casey", "Riley", "Drew", "Quinn", "Avery",
]

PRIORITY_WAIT = {
    "low": (60, 180),
    "medium": (20, 60),
    "high": (5, 20),
}


def log_ticket(
    customer_id: str,
    issue: str,
    priority: str = "medium",
    category: str = "general",
) -> dict:
    """
    Append a new support ticket to tickets.json.

    Tickets are appended rather than upserted to preserve audit history —
    the same append-only pattern used in event-sourced systems. The file is
    created if it does not exist, keeping the tool idempotent at the
    filesystem level.
    """
    tickets: list[dict] = _load(config.TICKETS_FILE)

    ticket_id = f"TKT{len(tickets) + 1:05d}"
    queue_position = len(
        [t for t in tickets if t.get("status") == "open"]
    ) + 1

    priority_key = priority.lower() if priority.lower() in PRIORITY_WAIT else "medium"
    wait_range = PRIORITY_WAIT[priority_key]
    estimated_wait = random.randint(*wait_range)

    new_ticket = {
        "ticket_id": ticket_id,
        "customer_id": customer_id,
        "issue": issue,
        "priority": priority,
        "category": category,
        "status": "open",
        "created_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "agent": None,
    }

    tickets.append(new_ticket)
    _save(config.TICKETS_FILE, tickets)

    return {
        "ticket_id": ticket_id,
        "queue_position": queue_position,
        "estimated_wait_minutes": estimated_wait,
        "status": "open",
        "category": category,
    }


# ---------------------------------------------------------------------------
# Tool 5: escalate_to_human
# ---------------------------------------------------------------------------

def escalate_to_human(
    customer_id: str,
    reason: str,
    urgency: str = "medium",
    summary: str = "",
) -> dict:
    """
    Record an escalation and simulate assigning a human agent.

    Returns a ticket_id so downstream systems (or the LLM) can reference
    the escalation. Agent assignment is randomised here; in production this
    would hit a workforce-management API.
    """
    # First log a ticket for audit trail
    ticket_result = log_ticket(
        customer_id=customer_id,
        issue=summary or reason,
        priority=urgency,
        category="escalation",
    )

    urgency_key = urgency.lower() if urgency.lower() in PRIORITY_WAIT else "medium"
    wait_range = PRIORITY_WAIT[urgency_key]
    wait_minutes = random.randint(*wait_range)
    agent_name = random.choice(AGENT_NAMES)

    return {
        "escalated": True,
        "agent_name": agent_name,
        "wait_minutes": wait_minutes,
        "ticket_id": ticket_result["ticket_id"],
        "urgency": urgency,
        "reason": reason,
        "message": (
            f"You've been connected to {agent_name}. "
            f"Estimated wait: {wait_minutes} minutes. "
            f"Reference: {ticket_result['ticket_id']}."
        ),
    }


# ---------------------------------------------------------------------------
# OpenAI-compatible tool schemas (used in main agent loop)
# ---------------------------------------------------------------------------

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_order_status",
            "description": "Get the current status, location, and ETA of an order by its order ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "The order ID, e.g. ORD00042",
                    }
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_faq",
            "description": "Search the FAQ knowledge base to answer common customer questions about shipping, returns, billing, and accounts.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The customer's question or keywords to search for.",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_account_status",
            "description": "Check a customer's account status, plan, and whether they have any billing issues.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {
                        "type": "string",
                        "description": "The customer ID, e.g. C001",
                    }
                },
                "required": ["customer_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "log_ticket",
            "description": "Create a support ticket in the system for tracking and follow-up.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "string", "description": "Customer ID"},
                    "issue": {"type": "string", "description": "Description of the issue"},
                    "priority": {
                        "type": "string",
                        "enum": ["low", "medium", "high"],
                        "description": "Ticket priority",
                    },
                    "category": {
                        "type": "string",
                        "enum": ["shipping", "returns", "billing", "technical", "account", "general", "escalation"],
                        "description": "Issue category",
                    },
                },
                "required": ["customer_id", "issue", "priority", "category"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "escalate_to_human",
            "description": "Escalate the conversation to a human agent. Use this when the customer is frustrated, the issue is complex, or you cannot resolve it autonomously.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "string", "description": "Customer ID"},
                    "reason": {"type": "string", "description": "Why the escalation is needed"},
                    "urgency": {
                        "type": "string",
                        "enum": ["low", "medium", "high"],
                        "description": "How urgent this escalation is",
                    },
                    "summary": {"type": "string", "description": "Brief summary of the conversation and issue"},
                },
                "required": ["customer_id", "reason", "urgency", "summary"],
            },
        },
    },
]

# Map tool name -> function for dispatch
TOOL_DISPATCH: dict[str, Any] = {
    "get_order_status": get_order_status,
    "search_faq": search_faq,
    "check_account_status": check_account_status,
    "log_ticket": log_ticket,
    "escalate_to_human": escalate_to_human,
}
