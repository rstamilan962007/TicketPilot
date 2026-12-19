"""Order lookup and refund eligibility tools for TicketPilot."""

from datetime import date
import json
import os
from pathlib import Path

# Build the path to data/orders.json relative to the project root
ORDERS_FILE = Path(__file__).resolve().parent.parent / "data" / "orders.json"
DEFAULT_REFERENCE_DATE = date(2026, 12, 19)
REFUND_WINDOW_DAYS = 30


def _load_orders() -> list[dict]:
    """Load sample orders from the JSON data file."""
    with open(ORDERS_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def lookup_order_status(order_id: str) -> dict:
    """Look up an order by its order ID and return its status details.

    Args:
        order_id: The order identifier (for example, "A123").

    Returns:
        A dictionary containing the order details if found, or a clear
        not-found/error message if the order cannot be retrieved.
    """
    if not isinstance(order_id, str):
        return {
            "found": False,
            "message": "Invalid order ID. Please provide the order ID as text.",
        }

    normalized_id = order_id.strip().upper()
    if not normalized_id:
        return {
            "found": False,
            "message": "Order ID cannot be empty. Please provide a valid order ID.",
        }

    try:
        orders = _load_orders()
    except FileNotFoundError:
        return {
            "found": False,
            "message": "Orders data file was not found.",
        }
    except json.JSONDecodeError:
        return {
            "found": False,
            "message": "Orders data file contains invalid JSON.",
        }

    for order in orders:
        if order.get("order_id", "").strip().upper() == normalized_id:
            return {
                "found": True,
                "order_id": order["order_id"],
                "product_name": order["product_name"],
                "status": order["status"],
                "delivery_location": order["delivery_location"],
            }

    return {
        "found": False,
        "order_id": normalized_id,
        "message": f"Order '{normalized_id}' not found.",
    }


def _resolve_reference_date(reference_date: date | str | None = None) -> date:
    """Resolve the reference date for refund window checks."""
    if isinstance(reference_date, date):
        return reference_date
    if isinstance(reference_date, str) and reference_date.strip():
        return date.fromisoformat(reference_date.strip())

    env_date = os.getenv("TICKETPILOT_REFERENCE_DATE", "").strip()
    if env_date:
        try:
            return date.fromisoformat(env_date)
        except ValueError:
            pass

    return DEFAULT_REFERENCE_DATE


def check_refund_eligibility(
    order_id: str,
    reference_date: date | str | None = None,
) -> dict:
    """Check whether an order is eligible for a refund under the support policy.

    Does not process any refund; only evaluates eligibility.
    """
    if not isinstance(order_id, str) or not order_id.strip():
        return {
            "order_id": "",
            "eligible": False,
            "reason": "Order ID is missing or invalid. Please provide a valid order ID.",
        }

    normalized_id = order_id.strip().upper()

    try:
        orders = _load_orders()
    except (FileNotFoundError, json.JSONDecodeError):
        return {
            "order_id": normalized_id,
            "eligible": False,
            "reason": "Unable to verify order records at this time.",
        }

    order = next(
        (item for item in orders if item.get("order_id", "").strip().upper() == normalized_id),
        None,
    )
    if order is None:
        return {
            "order_id": normalized_id,
            "eligible": False,
            "reason": f"Order '{normalized_id}' was not found.",
        }

    if order.get("already_refunded") is True:
        return {
            "order_id": order["order_id"],
            "eligible": False,
            "reason": f"Order '{order['order_id']}' has already been refunded.",
        }

    status = order.get("status")
    order_date_raw = order.get("order_date")
    if not isinstance(status, str) or not status.strip() or not isinstance(order_date_raw, str):
        return {
            "order_id": order["order_id"],
            "eligible": False,
            "reason": f"Order '{order['order_id']}' has incomplete information for refund verification.",
        }

    if status.strip().lower() == "cancelled":
        return {
            "order_id": order["order_id"],
            "eligible": False,
            "reason": f"Order '{order['order_id']}' is cancelled and not eligible for a refund.",
        }

    try:
        parsed_order_date = date.fromisoformat(order_date_raw.strip())
        ref_date = _resolve_reference_date(reference_date)
    except ValueError:
        return {
            "order_id": order["order_id"],
            "eligible": False,
            "reason": f"Order '{order['order_id']}' has an invalid order date.",
        }

    days_elapsed = (ref_date - parsed_order_date).days
    if days_elapsed > REFUND_WINDOW_DAYS:
        return {
            "order_id": order["order_id"],
            "eligible": False,
            "reason": (
                f"Order '{order['order_id']}' is outside the {REFUND_WINDOW_DAYS}-day "
                f"refund window (ordered {parsed_order_date.isoformat()}, {days_elapsed} days ago)."
            ),
        }

    return {
        "order_id": order["order_id"],
        "eligible": True,
        "reason": (
            f"Order '{order['order_id']}' ({order.get('product_name', 'item')}) is eligible "
            f"for a refund within the {REFUND_WINDOW_DAYS}-day window "
            f"(ordered {parsed_order_date.isoformat()}, {days_elapsed} days ago; "
            "refund has not been processed)."
        ),
    }
