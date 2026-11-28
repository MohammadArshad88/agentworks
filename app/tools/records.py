"""Tools: typed, validated tool functions the agent can call.

Sample data only — in-memory records for a fictional support desk, so
the agent can be tried without any real customer data. Each tool has a
``sensitive`` flag: non-sensitive tools run immediately; sensitive ones
(send email, refund, delete) never run without a human approval first —
see app/approvals. The agent only ever calls tools through this registry,
never by inventing an action.
"""

from __future__ import annotations

import copy

# --- Sample records (fictional) -------------------------------------------

CUSTOMERS = [
    {"customer_id": "CUST-101", "name": "Ava Patel", "email": "ava@example.com",
     "plan": "Pro", "since": "2024-03-01"},
    {"customer_id": "CUST-102", "name": "Liam Chen", "email": "liam@example.com",
     "plan": "Free", "since": "2025-01-15"},
    {"customer_id": "CUST-103", "name": "Maya Rao", "email": "maya@example.com",
     "plan": "Pro", "since": "2023-11-20"},
]

ORDERS = [
    {"order_id": "ORD-1001", "customer_id": "CUST-101", "item": "Wireless headphones",
     "amount": 89.99, "status": "delivered", "charged_twice": True},
    {"order_id": "ORD-1002", "customer_id": "CUST-102", "item": "USB-C hub",
     "amount": 34.50, "status": "shipped", "charged_twice": False},
    {"order_id": "ORD-1003", "customer_id": "CUST-103", "item": "Mechanical keyboard",
     "amount": 129.00, "status": "delivered", "charged_twice": False},
]

TICKETS: list[dict] = []
SENT_EMAILS: list[dict] = []


def lookup_customer(customer_id: str) -> dict | None:
    """Look up a customer by id (non-sensitive)."""
    for customer in CUSTOMERS:
        if customer["customer_id"] == customer_id:
            return copy.deepcopy(customer)
    return None


def lookup_customer_by_name(name: str) -> dict | None:
    """Look up a customer by name, case-insensitive (non-sensitive)."""
    for customer in CUSTOMERS:
        if customer["name"].lower() == name.strip().lower():
            return copy.deepcopy(customer)
    return None


def lookup_order(order_id: str) -> dict | None:
    """Look up an order by id (non-sensitive)."""
    for order in ORDERS:
        if order["order_id"] == order_id:
            return copy.deepcopy(order)
    return None


def create_ticket(customer_id: str, subject: str, priority: str = "normal") -> dict:
    """Create a support ticket (non-sensitive: it only records a request)."""
    ticket = {
        "ticket_id": f"TKT-{len(TICKETS) + 1:04d}",
        "customer_id": customer_id,
        "subject": subject,
        "priority": priority,
        "status": "open",
    }
    TICKETS.append(copy.deepcopy(ticket))
    return ticket


def draft_email(customer_id: str, subject: str, body: str) -> dict:
    """Draft (not send) an email to a customer (non-sensitive)."""
    customer = lookup_customer(customer_id)
    return {
        "to": customer["email"] if customer else "",
        "customer_id": customer_id,
        "subject": subject,
        "body": body,
        "status": "draft",
    }


def send_email(customer_id: str, subject: str, body: str) -> dict:
    """Send an email — SENSITIVE. Only run after an approval is granted."""
    customer = lookup_customer(customer_id)
    record = {
        "to": customer["email"] if customer else "",
        "customer_id": customer_id,
        "subject": subject,
        "body": body,
        "status": "sent",
    }
    SENT_EMAILS.append(copy.deepcopy(record))
    return record


def refund_order(order_id: str) -> dict:
    """Refund an order — SENSITIVE. Only run after an approval is granted."""
    for order in ORDERS:
        if order["order_id"] == order_id:
            order["status"] = "refunded"
            return copy.deepcopy(order)
    raise ValueError(f"unknown order: {order_id}")


def delete_record(record_id: str) -> dict:
    """Delete a record — SENSITIVE. Only run after an approval is granted."""
    for index, ticket in enumerate(TICKETS):
        if ticket["ticket_id"] == record_id:
            removed = TICKETS.pop(index)
            return {"deleted": removed["ticket_id"], "type": "ticket"}
    raise ValueError(f"unknown record: {record_id}")


# Registry: name -> (function, sensitive, description)
TOOLS = {
    "lookup_customer": (lookup_customer, False, "Look up a customer by id."),
    "lookup_order": (lookup_order, False, "Look up an order by id."),
    "create_ticket": (create_ticket, False, "Create a support ticket."),
    "draft_email": (draft_email, False, "Draft an email; does not send it."),
    "send_email": (send_email, True, "Send an email. Sensitive — needs approval."),
    "refund_order": (refund_order, True, "Refund an order. Sensitive — needs approval."),
    "delete_record": (delete_record, True, "Delete a record. Sensitive — needs approval."),
}


def is_sensitive(tool_name: str) -> bool:
    """True when *tool_name* is a sensitive tool."""
    entry = TOOLS.get(tool_name)
    return bool(entry and entry[1])
