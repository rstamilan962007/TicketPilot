# Week-1 TicketPilot – AI-Powered Support Ticket Assistant

TicketPilot is a beginner-friendly Python AI agent built with Google's Gemini API (`google-genai` SDK). It answers customer support questions about orders by deciding when to call a Python function to look up real order data instead of guessing.

> **Note:** TicketPilot is a learning project that uses **fictional sample orders** stored in `data/orders.json`. It is not connected to a real customer database or live shipping service.

---

## Why This Project Was Built

Large Language Models (LLMs) are great at understanding natural language, but on their own they do not know your private or live business data (like order statuses). If you ask a plain LLM *"Where is my order A123?"*, it cannot know the real answer unless it has a way to look it up.

TicketPilot was built to demonstrate **LLM Tool Calling (Function Calling)** in a clean, readable way:

```text
User Question → Gemini (LLM) → Tool Call Request → Python Function → Tool Result → Gemini Final Response
```

---

## What an LLM Tool Call Means

A **tool call** (or **function call**) lets the AI model pause and ask your Python program to run a specific function when it needs real data.

### How Gemini Communicates with Python in TicketPilot

1. **Tool Declaration:** In `agent/gemini_agent.py`, TicketPilot registers `lookup_order_status` with Gemini using `types.FunctionDeclaration`, describing what the function does and what `order_id` argument it expects.
2. **Gemini Decides:** When you ask a question, Gemini decides whether a tool is needed:
   - For general questions (like *"Hello, what can you do?"*), Gemini answers directly without calling any tool.
   - For order questions (like *"Where is my order A123?"*), Gemini replies with a structured **function-call request** (`lookup_order_status` with `{"order_id": "A123"}`).
3. **Safe Python Execution:** `agent/tool_handler.py` validates that the requested tool name is in the `AVAILABLE_TOOLS` allowlist and checks the arguments, then runs `lookup_order_status("A123")` from `tools/order_tools.py`.
4. **Result Returned to Gemini:** Python wraps the dictionary result using `types.Part.from_function_response(...)` and sends it back to Gemini.
5. **Grounded Final Answer:** Gemini reads the actual Python result and writes a natural-language reply. If `found` is `False`, Gemini tells you the order was not found rather than inventing details.

---

## Project Folder Structure

```text
TicketPilot/
├── agent/
│   ├── __init__.py
│   ├── gemini_agent.py      # Gemini client, tool schema, and tool-calling loop
│   └── tool_handler.py      # Validates and executes allowed Python tools
├── data/
│   └── orders.json          # 6 fictional sample orders (A123–A128)
├── tests/
│   └── test_tools.py        # Unit tests and mocked agent workflow tests
├── tools/
│   ├── __init__.py
│   └── order_tools.py       # lookup_order_status(order_id) implementation
├── main.py                  # Interactive terminal CLI
├── requirements.txt         # Project dependencies
├── README.md                # Project documentation
├── .env.example             # API key template
├── .env                     # Your local secret API key (ignored by Git)
└── .gitignore               # Protects .env, venv/, and cache files
```

---

## Installation Steps

1. **Create and activate a virtual environment** (Python 3.11+ recommended; tested on Python 3.14.7):

   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

2. **Install dependencies:**

   ```powershell
   .\venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

   Required packages in `requirements.txt`:
   - `google-genai`
   - `python-dotenv`
   - `pytest`

---

## API Key Configuration

1. Copy `.env.example` to `.env` (or edit `.env` if it already exists):

   ```env
   GEMINI_API_KEY=your_api_key_here
   ```

2. Replace `your_api_key_here` with your real Gemini API key from Google AI Studio.
3. **Never commit `.env` or share your real API key.** `.gitignore` is configured to ignore `.env`, `venv/`, `__pycache__/`, `*.pyc`, and `.pytest_cache/`.

---

## How to Run TicketPilot

Start the interactive CLI:

```powershell
.\venv\Scripts\python.exe main.py
```

Type `exit` or `quit` when you want to close the assistant.

---

## Example Questions and Outputs

### 1. Existing Order (`A123`)
```text
You: Where is my order A123?

[User Question] Where is my order A123?
[Gemini Function Call #1] lookup_order_status({'order_id': 'A123'})
[Python Tool Execution] Executing 'lookup_order_status'...
[Actual Tool Result] {'found': True, 'order_id': 'A123', 'product_name': 'Wireless Noise-Cancelling Headphones', 'status': 'Shipped', 'delivery_location': 'Bengaluru, Karnataka'}

TicketPilot: Your order **A123** for the **Wireless Noise-Cancelling Headphones** has been **Shipped** and is currently on its way to **Bengaluru, Karnataka**.
```

### 2. Unknown Order (`A999`)
```text
You: Check order A999.

[User Question] Check order A999.
[Gemini Function Call #1] lookup_order_status({'order_id': 'A999'})
[Python Tool Execution] Executing 'lookup_order_status'...
[Actual Tool Result] {'found': False, 'order_id': 'A999', 'message': "Order 'A999' not found."}

TicketPilot: I'm sorry, but order A999 could not be found in our system. Please double-check the order ID and let me know if you'd like me to try looking it up again!
```

### 3. General Conversation (No Tool Needed)
```text
You: Hello, what can you do?

[User Question] Hello, what can you do?
[Gemini Tool Request] None (answered directly)

TicketPilot: Hello! I'm TicketPilot, your friendly customer support assistant.
I can help you look up the status of your orders, check what product was purchased, and see where it's being delivered.
If you have an order you'd like to check, just let me know your order ID (for example, "A123"), and I'll look it up for you!
```

---

## Running Tests

Run the automated test suite (which tests `lookup_order_status`, `tool_handler.py`, and mocked `run_support_agent` workflows without needing live API calls):

```powershell
.\venv\Scripts\python.exe -m pytest -v
```

---

## Current Limitations

- **Fictional sample data:** Only the 6 sample orders (`A123`–`A128`) in `data/orders.json` are available.
- **Single-turn CLI:** Each question in `main.py` runs independently and does not remember earlier messages in the terminal session.
- **Single tool:** Only `lookup_order_status` is implemented at this stage.
- **External API dependency:** Live queries require an internet connection, a valid `GEMINI_API_KEY`, and Gemini API availability.
