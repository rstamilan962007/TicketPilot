"""Support ticket classification and escalation tools for TicketPilot."""

import re

VALID_CATEGORIES = ("billing", "shipping", "bug", "other")

# High-priority billing/refund terms (take precedence over shipping on overlaps).
_PRIMARY_BILLING_PATTERNS = (
    r"\brefunds?\b",
    r"\bmoney\s+back\b",
    r"\bduplicate\s+payments?\b",
    r"\bdouble\s+charg(?:e|ed|es)\b",
    r"\bovercharg(?:e|ed|es)\b",
    r"\bbilling\b",
    r"\bcharg(?:e|ed|es)\b",
    r"\bpayments?\b",
    r"\breimburs(?:e|ed|ement)\b",
)

# Software defect / technical error terms.
_BUG_PATTERNS = (
    r"\bbugs?\b",
    r"\bcrash(?:es|ed|ing)?\b",
    r"\b500\s+error\b",
    r"\bexceptions?\b",
    r"\bglitch(?:es)?\b",
    r"\bspinners?\b",
    r"\bfreez(?:e|es|ing)\b",
    r"\bfrozen\b",
    r"\blogin\b",
    r"\bsign\s+in\b",
    r"\bnot\s+loading\b",
    r"\berrors?\b",
)

# Shipping / tracking / delivery terms.
_SHIPPING_PATTERNS = (
    r"\bshipping\b",
    r"\bshipped\b",
    r"\bshipments?\b",
    r"\bdeliver(?:y|ed|ing)?\b",
    r"\btrack(?:ing|ed)?\b",
    r"\bpackages?\b",
    r"\bdelay(?:ed|s)?\b",
    r"\bwhere\s+is\s+my\s+order\b",
    r"\bout\s+for\s+delivery\b",
    r"\bcourier\b",
)

# Secondary billing terms (checked after bug/shipping to avoid misclassifying e.g. invoice export bugs).
_SECONDARY_BILLING_PATTERNS = (
    r"\binvoices?\b",
    r"\breceipts?\b",
    r"\bpric(?:e|ing)\b",
    r"\bfees?\b",
    r"\bsubscriptions?\b",
)


def _matches_any(text: str, patterns: tuple[str, ...]) -> bool:
    return any(re.search(pattern, text) for pattern in patterns)


def classify_ticket_category(text: str) -> str:
    """Classify support ticket text into one of: billing, shipping, bug, other."""
    if not isinstance(text, str) or not text.strip():
        return "other"

    normalized = text.lower().strip()

    if _matches_any(normalized, _PRIMARY_BILLING_PATTERNS):
        return "billing"
    if _matches_any(normalized, _BUG_PATTERNS):
        return "bug"
    if _matches_any(normalized, _SHIPPING_PATTERNS):
        return "shipping"
    if _matches_any(normalized, _SECONDARY_BILLING_PATTERNS):
        return "billing"
    return "other"


def escalate_to_human(reason: str) -> dict:
    """Flag a support ticket for human review with a clear reason."""
    if not isinstance(reason, str) or not reason.strip():
        return {
            "escalated": False,
            "error": "Escalation reason cannot be empty.",
        }

    return {
        "escalated": True,
        "reason": reason.strip(),
        "message": "Ticket has been flagged for human support review.",
    }
