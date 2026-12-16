"""Order lookup tools for TicketPilot."""

import json
from pathlib import Path

# Build the path to data/orders.json relative to the project root
ORDERS_FILE = Path(__file__).resolve().parent.parent / "data" / "orders.json"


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
