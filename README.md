# TicketPilot – Multi-Turn Customer Support Triage Agent

TicketPilot is a Python-based AI customer support agent powered by Google's Gemini API (`google-genai` SDK).

It combines an interactive order-status assistant with a multi-turn support ticket triage system. The agent classifies customer tickets, looks up order information, checks refund eligibility, and escalates unclear cases for human review.

The project demonstrates how an AI agent can use multiple Python tools, process their results, and prepare a structured customer support response.

> **Project scope:** TicketPilot is a learning and internship project. It uses fictional orders and support tickets. It is not connected to a real customer database, payment processor, or shipping carrier.

## 1. Project Features

### Week 1 – Interactive Order Support

- Interactive terminal-based customer support assistant.
- Gemini-powered conversation using `run_support_agent()`.
- Plain-text Gemini helper using `ask_gemini()`.
- Order lookup using `lookup_order_status(order_id)`.
- Order information retrieved from `data/orders.json`.
- Safe tool allowlist and argument validation.
- Function response handling using Gemini's tool-calling interface.
- 14 automated unit and mocked-agent tests.

### Week 2 – Multi-Turn Ticket Triage

- 12 fictional customer support tickets.
- Automatic classification into four categories:
  - `billing`
  - `shipping`
  - `bug`
  - `other`
- Refund eligibility checking based on a 30-day policy.
- Human escalation for ambiguous or unresolved tickets.
- Multi-turn Gemini tool-calling workflow.
- Maximum five-round safety limit.
- Batch processing with individual ticket results.
- Retry handling for temporary Gemini API errors (429/503).
- Structured JSON output.
- 11 additional automated tests.

**Total automated tests: 25**

## 2. Project Architecture

```text
TicketPilot/
│
├── agent/
│   ├── __init__.py
│   ├── gemini_agent.py
│   └── tool_handler.py
│
├── data/
│   ├── orders.json
│   └── tickets.json
│
├── tests/
│   ├── test_tools.py
│   └── test_triage.py
│
├── tools/
│   ├── __init__.py
│   ├── order_tools.py
│   └── triage_tools.py
│
├── main.py
├── requirements.txt
├── README.md
├── .env.example
├── .env                 # Local secret; not committed
└── .gitignore
```

### Main Components

| Component | Responsibility |
|---|---|
| `main.py` | Interactive CLI and batch processing |
| `agent/gemini_agent.py` | Gemini integration, multi-turn agent loop, retries and safety cap |
| `agent/tool_handler.py` | Tool allowlist, argument validation and function responses |
| `tools/order_tools.py` | Order lookup and refund eligibility |
| `tools/triage_tools.py` | Ticket classification and human escalation |
| `data/orders.json` | Six fictional orders (A123–A128) |
| `data/tickets.json` | Twelve fictional support tickets (T001–T012) |
| `tests/` | Automated unit and mocked-agent tests |

## 3. Available Tools

TicketPilot uses four Python tools.

| Tool | File | Purpose |
|---|---|---|
| `lookup_order_status(order_id)` | `tools/order_tools.py` | Retrieves order status and delivery information |
| `classify_ticket_category(text)` | `tools/triage_tools.py` | Classifies a support ticket into one of four categories |
| `check_refund_eligibility(order_id)` | `tools/order_tools.py` | Checks refund eligibility using the fictional refund policy |
| `escalate_to_human(reason)` | `tools/triage_tools.py` | Flags tickets that need human review |

### Tool Behaviour

**1. Order lookup**

Returns information such as:
- Whether the order exists.
- Order ID.
- Product name.
- Order status.
- Delivery location.

**2. Ticket classification**

Uses deterministic keyword rules to classify tickets.

Example:

```python
classify_ticket_category(
    "I was charged twice for my order"
)
```

Expected category:

```text
billing
```

**3. Refund eligibility**

Checks whether an order:
- Exists in the sample order database.
- Is within the 30-day refund window.
- Has not already been refunded.
- Has not been cancelled.

This tool only checks eligibility. It does not process refunds.

**4. Human escalation**

Flags unclear or unresolved tickets for human review and returns escalation information.

## 4. Multi-Turn Agent Workflow

TicketPilot uses a manual multi-turn tool-calling loop.

```text
Customer Support Ticket
          |
          v
     Gemini receives ticket
          |
          v
   Gemini requests a tool
          |
          v
 Python validates tool and arguments
          |
          v
      Tool executes
          |
          v
 Python returns FunctionResponse
          |
          v
 Gemini receives tool result
          |
          v
 Requests another tool if needed
          |
          v
    Generates final response
          |
          v
       Structured JSON
```

The agent can call multiple tools across multiple rounds.

For example, a refund-related ticket may require:

1. `classify_ticket_category()`
2. `lookup_order_status()`
3. `check_refund_eligibility()`

The Gemini SDK's automatic function calling is disabled for this workflow using `AutomaticFunctionCallingConfig(disable=True)`. This allows the Python application to control tool execution and preserve the conversation history.

## 5. Safety Mechanisms

### Five-Round Safety Cap

The agent uses a maximum of five tool-calling rounds.

If Gemini does not produce a final response within the limit:

- The loop stops.
- A warning is logged.
- Processing status becomes `safety_cap_reached`.
- Human escalation is required.
- A structured fallback response is returned.

### Tool Validation

The tool handler checks requested tools against an allowlist and validates their arguments before execution.

### API Retry Handling

Temporary Gemini API errors such as HTTP 429 and 503 are handled using bounded exponential backoff.

If retries are exhausted, the affected ticket is recorded as failed. Batch processing can continue with the remaining tickets.

## 6. Fictional Refund Policy

The project uses a configurable 30-day refund window.

The reference date can be configured using:

```text
TICKETPILOT_REFERENCE_DATE
```

The default reference date is `2026-12-19` for deterministic testing.

| Condition | Result |
|---|---|
| Order is within 30 days and not refunded | Eligible |
| Order already refunded | Ineligible |
| Order cancelled | Ineligible |
| Order older than 30 days | Ineligible |
| Order not found or missing information | Ineligible |

Example sample orders:

- `A125`: Already refunded.
- `A127`: Cancelled.
- `A128`: Outside the 30-day window.
- `A126`: Eligible under the sample policy.

**Important:** TicketPilot never claims that a refund has been processed. It only reports eligibility.

## 7. Installation and Configuration

### Requirements

- Python 3.10 or later.
- Google Gemini API key.
- Internet connection for live Gemini requests.

### Step 1 – Clone the Repository

```powershell
git clone https://github.com/rstamilan962007/TicketPilot.git
cd TicketPilot
```

### Step 2 – Create a Virtual Environment

```powershell
python -m venv venv
```

Activate it:

```powershell
.\venv\Scripts\Activate.ps1
```

### Step 3 – Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

### Step 4 – Configure the API Key

Create a `.env` file using `.env.example` as a template.

Add your Gemini API key:

```env
GEMINI_API_KEY=your_gemini_api_key_here
```

Optional configuration:

```env
GEMINI_MODEL=gemini-3.5-flash-lite
TICKETPILOT_REFERENCE_DATE=2026-12-19
```

Use a model supported by your Gemini API account.

**Security:** Never upload `.env` or expose your actual API key in GitHub, screenshots, or public posts.

## 8. Running TicketPilot

### Interactive Mode – Week 1

```powershell
python main.py
```

Starts the interactive order support assistant.

### Batch Triage Mode – Week 2

```powershell
python main.py --batch --delay 3.0
```

Processes the sample support tickets and generates a JSON results file.

Available options:

| Option | Description |
|---|---|
| `--tickets` | Input ticket JSON file |
| `--output` | Output results JSON file |
| `--delay` | Delay between ticket requests |

Default paths:

```text
Input:  data/tickets.json
Output: data/triage_results.json
```

A higher delay can help reduce API rate-limit errors.

## 9. Running Automated Tests

Run:

```powershell
python -m pytest -v
```

The test suite covers:

- Order lookup functionality.
- Ticket classification.
- Refund eligibility.
- Tool argument validation.
- Tool execution and response handling.
- Multi-turn agent behaviour.
- Safety-cap handling.
- Error handling and escalation.

The project contains **25 automated unit and mocked-agent tests**.

These tests do not require a live Gemini API key.

## 10. Example Batch Output

Example for ticket `T002`:

```text
============================================================
Ticket ID: T002
Subject: Refund request for Ergonomic Laptop Stand
Category: billing
Status: success
Tool-Calling Rounds: 2

Tools Called (3):

1. classify_ticket_category
   Result: billing

2. lookup_order_status
   Order ID: A126
   Product: Ergonomic Laptop Stand
   Status: Delivered

3. check_refund_eligibility
   Eligible: True
   Reason: Within the 30-day refund window.

Escalation Required: False

Drafted Reply:
Your order is currently eligible for a refund under
the sample 30-day refund policy. Would you like to
proceed with the next step?
```

The example demonstrates how the agent combines classification, order lookup, and refund eligibility results before preparing its response.

## 11. Manual Review and Verification

During development, classification edge cases were reviewed.

One example was:

```text
App crash when exporting invoice PDF.
The application throws a 500 error.
```

The word `invoice` could incorrectly suggest a billing issue, while `crash` and `500 error` indicate a software bug.

The classification rules were adjusted to prioritise strong bug-related patterns over secondary billing keywords.

The batch runner was also tested against API rate-limit errors. When an individual ticket exhausts its retries, it records the failure and continues processing the remaining tickets.

## 12. Known Limitations and Future Improvements

### Current Limitations

- The project uses fictional JSON data rather than a real database.
- Classification is keyword-based and can struggle with complex or mixed-language messages.
- Gemini API free-tier quotas may cause HTTP 429 errors.
- Refund checking does not connect to a payment system.
- Human escalation is represented in the application; it does not send a real support notification.

### Future Improvements

- Integrate a database for persistent order and ticket records.
- Improve classification with confidence scoring.
- Add a real support dashboard.
- Connect to a ticketing system through an API or webhook.
- Add conversation history and customer feedback.
- Improve multilingual ticket understanding.

## 13. Learning Outcomes

Through TicketPilot, I explored:

- Building AI agents with Google's Gemini API.
- Function calling and Python tool integration.
- Multi-turn agent workflows.
- Deterministic classification.
- Policy-based decision-making.
- Input validation and safe tool execution.
- Error handling and API rate limits.
- Unit testing and mocked-agent testing.
- Batch processing and structured JSON results.

## 14. Project Repository

**GitHub:** https://github.com/rstamilan962007/TicketPilot

---

*TicketPilot is an educational AI agent project developed as part of my AI engineering internship learning journey.*
