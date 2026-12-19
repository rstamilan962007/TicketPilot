# TicketPilot â€“ Multi-Turn Customer Support Triage Agent

TicketPilot is a Python AI customer support agent built with Google's Gemini API (`google-genai` SDK). It combines **Week 1** interactive order-status lookup with **Week 2** multi-turn support ticket triage, deterministic classification, policy-based refund eligibility checking, human escalation, a 5-round safety cap, and batch processing.

> **Note:** TicketPilot is a learning/internship project that uses **fictional sample orders** (`data/orders.json`) and **fictional support tickets** (`data/tickets.json`). It is not connected to a real customer database, payment processor, or live shipping carrier.

---

## Week 1 vs. Week 2 Functionality

### Week 1 (Preserved)
- Interactive terminal CLI (`python main.py`) powered by `run_support_agent()`.
- Plain-text Gemini helper (`ask_gemini()`).
- Order lookup tool `lookup_order_status(order_id)` backed by `data/orders.json` (`A123`â€“`A128`).
- Safe allowlist execution and `FunctionResponse` wrapping in `agent/tool_handler.py`.
- 14 automated unit and mocked-agent tests in `tests/test_tools.py`.

### Week 2 (Added)
- **12-ticket dataset** in `data/tickets.json` (`T001`â€“`T012`).
- **3 new tools**:
  - `classify_ticket_category(text)` â€” deterministic classification into `billing`, `shipping`, `bug`, or `other`.
  - `check_refund_eligibility(order_id, reference_date=None)` â€” evaluates refund eligibility without processing refunds.
  - `escalate_to_human(reason)` â€” flags ambiguous or unresolvable tickets for human review.
- **Manual multi-turn tool-calling loop** (`triage_ticket()`) with `AutomaticFunctionCallingConfig(disable=True)`, sequential rounds, and multiple tool calls per turn.
- **5-round safety cap** returning a structured `safety_cap_reached` fallback with `escalation_required=True`.
- **Structured JSON output** with defensive parsing and authoritative tool-derived `category`.
- **Batch runner** (`python main.py --batch`) with failure isolation, per-ticket trace, aggregate summary, bounded `429`/`503` exponential backoff, and JSON export to `data/triage_results.json`.
- **11 additional mocked/unit tests** in `tests/test_triage.py` (25 total passing tests).

---

## Folder Structure

```text
TicketPilot/
â”œâ”€â”€ agent/
â”‚   â”œâ”€â”€ __init__.py
â”‚   â”œâ”€â”€ gemini_agent.py      # Gemini client, Week 1 & Week 2 agents, retry/safety cap
â”‚   â””â”€â”€ tool_handler.py      # Tool allowlist, argument validation, FunctionResponse builder
â”œâ”€â”€ data/
â”‚   â”œâ”€â”€ orders.json          # 6 fictional orders (A123â€“A128) with order_date & already_refunded
â”‚   â””â”€â”€ tickets.json         # 12 fictional support tickets (T001â€“T012)
â”œâ”€â”€ tests/
â”‚   â”œâ”€â”€ test_tools.py        # 14 Week 1 unit & mocked-agent tests
â”‚   â””â”€â”€ test_triage.py       # 11 Week 2 unit & mocked-triage tests
â”œâ”€â”€ tools/
â”‚   â”œâ”€â”€ __init__.py
â”‚   â”œâ”€â”€ order_tools.py       # lookup_order_status & check_refund_eligibility
â”‚   â””â”€â”€ triage_tools.py      # classify_ticket_category & escalate_to_human
â”œâ”€â”€ main.py                  # Interactive CLI (default) and --batch triage runner
â”œâ”€â”€ requirements.txt         # google-genai, python-dotenv, pytest
â”œâ”€â”€ README.md                # Project documentation
â”œâ”€â”€ .env.example             # API key template
â”œâ”€â”€ .env                     # Local secret API key (gitignored)
â””â”€â”€ .gitignore               # Excludes .env, venv/, caches, and generated triage_results.json
```

---

## Tool Descriptions

| Tool | Location | Purpose |
| :--- | :--- | :--- |
| `lookup_order_status(order_id)` | `tools/order_tools.py` | Returns `found`, `order_id`, `product_name`, `status`, and `delivery_location` (or a not-found message). |
| `classify_ticket_category(text)` | `tools/triage_tools.py` | Deterministically returns one of `billing`, `shipping`, `bug`, or `other`. Handles overlaps (e.g., refund for delayed shipping -> `billing`; PDF export crash -> `bug`). |
| `check_refund_eligibility(order_id)` | `tools/order_tools.py` | Evaluates the refund policy and returns `{order_id, eligible, reason}`. Never processes a refund. |
| `escalate_to_human(reason)` | `tools/triage_tools.py` | Flags ambiguous or unresolved tickets for human review (`{escalated: True, reason, message}`). |

---

## Multi-Turn Agent Workflow & Safety Cap

```text
Customer Ticket
  â†’ Gemini receives ticket (AutomaticFunctionCallingConfig(disable=True))
  â†’ Gemini requests tool(s) (e.g. classify_ticket_category)
  â†’ Python validates tool & args, executes tool, logs result
  â†’ FunctionResponse returned to Gemini (conversation history preserved)
  â†’ Gemini requests additional tool(s) if needed (e.g. lookup_order_status + check_refund_eligibility)
  â†’ Gemini returns final JSON reply (or 5-round safety cap triggers escalation)
```

- **Safety Cap (`max_rounds = 5`)**: If the model does not produce a final response within 5 rounds, `triage_ticket()` logs a warning, stops safely, sets `processing_status = "safety_cap_reached"`, sets `escalation_required = True`, and returns a structured fallback reply.

---

## Fictional Refund Policy

Evaluated against a configurable reference date (`TICKETPILOT_REFERENCE_DATE` or `reference_date` parameter, defaulting to `2026-12-19` for deterministic tests):

- **Refund Window**: **30 days** from `order_date`.
- **Already Refunded (`already_refunded: true`)**: Ineligible (`A125`).
- **Cancelled (`status == "Cancelled"`)**: Ineligible (`A127`).
- **Outside 30-Day Window (`days_elapsed > 30`)**: Ineligible (`A128`, ordered `2026-10-15`).
- **Unknown or Incomplete Order**: Ineligible with an explicit reason (`A999`, missing ID).
- **Eligible**: Found, not cancelled, not already refunded, and within 30 days (`A126`). The agent never claims a refund has already been processed.

---

## Installation & Configuration (Windows PowerShell)

1. **Create and activate the virtual environment:**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
2. **Install dependencies:**
   ```powershell
   .\venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
3. **Configure `.env`:**
   Copy `.env.example` to `.env` and set your key (never commit `.env`):
   ```env
   GEMINI_API_KEY=your_api_key_here
   ```
   Optional environment variables:
   - `GEMINI_MODEL` (defaults to `gemini-3.5-flash-lite`)
   - `TICKETPILOT_REFERENCE_DATE` (ISO `YYYY-MM-DD`, defaults to `2026-12-19`)

---

## Usage Commands (Windows PowerShell)

### Interactive Mode (Week 1)
```powershell
.\venv\Scripts\python.exe main.py
```

### Batch Triage Mode (Week 2)
```powershell
.\venv\Scripts\python.exe main.py --batch --delay 1.0
```
Options:
- `--tickets <path>`: Input tickets JSON (default: `data/tickets.json`)
- `--output <path>`: Output results JSON (default: `data/triage_results.json`)
- `--delay <seconds>`: Delay between tickets to manage API rate limits (default: `1.0`)

### Run Automated Tests (No Live API Key Required)
```powershell
.\venv\Scripts\python.exe -m pytest -v
```

---

## Example Batch Output (`T002`)

```text
============================================================
Ticket ID: T002
Subject: Refund request for Ergonomic Laptop Stand
Category: billing
Status: success
Tool-Calling Rounds: 2
Tools Called (3):
  #1 classify_ticket_category
     Args: {'text': 'Refund request for Ergonomic Laptop Stand ...'}
     Result: billing
  #2 lookup_order_status
     Args: {'order_id': 'A126'}
     Result: {'found': True, 'order_id': 'A126', 'product_name': 'Ergonomic Laptop Stand', 'status': 'Delivered', 'delivery_location': 'Pune, Maharashtra'}
  #3 check_refund_eligibility
     Args: {'order_id': 'A126'}
     Result: {'order_id': 'A126', 'eligible': True, 'reason': "Order 'A126' (Ergonomic Laptop Stand) is eligible for a refund within the 30-day window (ordered 2026-12-01, 18 days ago; refund has not been processed)."}
Escalation Required: False
Drafted Reply: Hello, Thank you for reaching out to us. We have checked your order A126 (Ergonomic Laptop Stand), which was delivered to Pune, Maharashtra. According to our policy, your order is currently eligible for a refund because it is within the 30-day return window...
```

---

## Live Verification & Manual Review Evidence

- **Live Batch Run (`main.py --batch --delay 1.0`)**:
  - **11/12 tickets** (`T001`â€“`T007`, `T009`â€“`T012`) succeeded with accurate categories, grounded replies, and multi-tool orchestration (8 multi-tool tickets, 23 total tool calls).
  - **1/12 ticket (`T008`)** hit a live `429` rate limit after 3 exponential-backoff retries (`2.0s`, `4.0s`, `8.0s`). Batch failure isolation worked as designed: `T008` was recorded as `processing_status: "failed"`, `escalation_required: true`, and processing continued cleanly for `T009`â€“`T012`.
- **Classification Edge-Case Review**:
  - During design, `T006` (*"App crash when exporting invoice PDF ... throws a 500 error"*) exposed a potential keyword overlap between `invoice` (`billing`) and `crash`/`500 error` (`bug`). Splitting billing patterns into primary refund/payment terms and secondary billing terms (`invoice`, `receipt`) placed `_BUG_PATTERNS` ahead of secondary billing terms, ensuring `T006` classifies accurately as `bug`.

---

## Known Limitations & Future Improvements

- **API Rate Limits**: Free-tier Gemini quotas can trigger `429` responses during rapid batch runs; use `--delay 3.0` or higher when running live batches.
- **Keyword Classifier**: Deterministic keyword rules can be fooled by mixed phrasing (e.g., *"billing portal throws a 500 error"*). Future versions could combine keyword rules with structured LLM confidence checks.
- **Persistence**: `orders.json` is static; a future improvement would integrate a database and real ticketing webhook.

