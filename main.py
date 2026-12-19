"""Interactive CLI and batch ticket triage runner for TicketPilot."""

import argparse
import json
from pathlib import Path
import time

from agent.gemini_agent import get_configured_model, run_support_agent, triage_ticket

DEFAULT_TICKETS_FILE = Path(__file__).resolve().parent / "data" / "tickets.json"
DEFAULT_OUTPUT_FILE = Path(__file__).resolve().parent / "data" / "triage_results.json"


def display_interaction(result: dict) -> None:
    """Print the full tool-calling trace and final answer clearly."""
    print(f"\n[User Question] {result['question']}")

    if not result["tool_calls"]:
        print("[Gemini Tool Request] None (answered directly)")
    else:
        for index, call in enumerate(result["tool_calls"], start=1):
            print(
                f"[Gemini Function Call #{index}] "
                f"{call['name']}({call['args']})"
            )
            print(f"[Python Tool Execution] Executing '{call['name']}'...")
            print(f"[Actual Tool Result] {call['result']}")

    print(f"\nTicketPilot: {result['answer']}\n")


def display_triage_result(ticket: dict, result: dict) -> None:
    """Print structured triage details for a single support ticket."""
    print("=" * 60)
    print(f"Ticket ID: {result['ticket_id']}")
    print(f"Subject: {ticket.get('subject', '')}")
    print(f"Category: {result['category']}")
    print(f"Status: {result['processing_status']}")
    print(f"Tool-Calling Rounds: {result['rounds_used']}")

    tools_called = result.get("tools_called", [])
    if not tools_called:
        print("Tools Called: None")
    else:
        print(f"Tools Called ({len(tools_called)}):")
        for index, call in enumerate(tools_called, start=1):
            print(f"  #{index} {call['name']}")
            print(f"     Args: {call['args']}")
            print(f"     Result: {call['result']}")

    print(f"Escalation Required: {result['escalation_required']}")
    print(f"Drafted Reply: {result['drafted_reply']}")
    if result.get("error"):
        print(f"Error: {result['error']}")


def build_batch_summary(results: list[dict]) -> dict:
    """Compute aggregate metrics across all processed tickets."""
    category_distribution: dict[str, int] = {}
    total_tool_calls = 0
    multi_tool_tickets = 0
    escalated_tickets = 0
    safety_cap_events = 0
    successful_tickets = 0
    failed_tickets = 0

    for item in results:
        status = item.get("processing_status")
        if status == "success":
            successful_tickets += 1
        elif status == "safety_cap_reached":
            safety_cap_events += 1
            failed_tickets += 1
        else:
            failed_tickets += 1

        category = item.get("category", "other")
        category_distribution[category] = category_distribution.get(category, 0) + 1

        tools_called = item.get("tools_called", [])
        total_tool_calls += len(tools_called)
        distinct_tools = {
            call.get("name") for call in tools_called if call.get("name")
        }
        if len(distinct_tools) > 1 or len(tools_called) > 1:
            multi_tool_tickets += 1

        if item.get("escalation_required"):
            escalated_tickets += 1

    return {
        "total_tickets": len(results),
        "successful_tickets": successful_tickets,
        "failed_tickets": failed_tickets,
        "category_distribution": category_distribution,
        "total_tool_calls": total_tool_calls,
        "multi_tool_tickets": multi_tool_tickets,
        "escalated_tickets": escalated_tickets,
        "safety_cap_events": safety_cap_events,
    }


def display_batch_summary(summary: dict) -> None:
    """Print the batch processing summary report."""
    print("=" * 60)
    print("BATCH TRIAGE SUMMARY")
    print("=" * 60)
    print(f"Total tickets: {summary['total_tickets']}")
    print(f"Successful tickets: {summary['successful_tickets']}")
    print(f"Failed tickets: {summary['failed_tickets']}")
    print(f"Category distribution: {summary['category_distribution']}")
    print(f"Total tool calls: {summary['total_tool_calls']}")
    print(f"Multi-tool tickets: {summary['multi_tool_tickets']}")
    print(f"Escalated tickets: {summary['escalated_tickets']}")
    print(f"Safety-cap events: {summary['safety_cap_events']}")


def run_batch_triage(
    tickets_path: Path = DEFAULT_TICKETS_FILE,
    output_path: Path = DEFAULT_OUTPUT_FILE,
    delay_seconds: float = 1.0,
    model: str | None = None,
    client=None,
    triage_fn=triage_ticket,
    sleep_fn=time.sleep,
) -> dict:
    """Process all tickets in a JSON dataset and save structured results."""
    with open(tickets_path, "r", encoding="utf-8") as file:
        tickets = json.load(file)

    active_model = (model or get_configured_model()).strip()
    results: list[dict] = []

    for index, ticket in enumerate(tickets):
        try:
            result = triage_fn(ticket, model=active_model, client=client)
        except Exception as error:
            result = {
                "ticket_id": str(ticket.get("ticket_id", "UNKNOWN")),
                "category": "other",
                "tools_called": [],
                "drafted_reply": (
                    "We encountered an unexpected error processing this ticket. "
                    "It has been flagged for human support review."
                ),
                "escalation_required": True,
                "rounds_used": 0,
                "processing_status": "failed",
                "error": str(error),
            }

        results.append(result)
        display_triage_result(ticket, result)

        if delay_seconds > 0 and index < len(tickets) - 1:
            sleep_fn(delay_seconds)

    summary = build_batch_summary(results)
    display_batch_summary(summary)

    output_payload = {
        "model": active_model,
        "summary": summary,
        "results": results,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(output_payload, file, indent=2)

    print(f"\nSaved batch triage results to: {output_path}")
    return output_payload


def run_interactive_cli() -> None:
    """Run the interactive Week 1 TicketPilot terminal assistant."""
    print("Welcome to TicketPilot!")
    print("Ask me about your order (type 'exit' to quit):\n")

    while True:
        try:
            user_input = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nGoodbye!")
            break

        if not user_input:
            continue

        if user_input.lower() in {"exit", "quit"}:
            print("Goodbye!")
            break

        try:
            result = run_support_agent(user_input)
            display_interaction(result)
        except (ValueError, RuntimeError) as error:
            print(f"\nError: {error}\n")


def main() -> None:
    """Entry point for interactive CLI or batch triage mode."""
    parser = argparse.ArgumentParser(description="TicketPilot Customer Support Agent")
    parser.add_argument(
        "--batch",
        action="store_true",
        help="Process all tickets in data/tickets.json in batch mode.",
    )
    parser.add_argument(
        "--tickets",
        type=Path,
        default=DEFAULT_TICKETS_FILE,
        help="Path to input tickets JSON file.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_FILE,
        help="Path to save batch triage JSON results.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="Delay in seconds between tickets in batch mode.",
    )
    args = parser.parse_args()

    if args.batch:
        run_batch_triage(
            tickets_path=args.tickets,
            output_path=args.output,
            delay_seconds=args.delay,
        )
    else:
        run_interactive_cli()


if __name__ == "__main__":
    main()
