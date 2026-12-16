"""Interactive command-line interface for TicketPilot."""

from agent.gemini_agent import run_support_agent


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


def main() -> None:
    """Run the interactive TicketPilot terminal assistant."""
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


if __name__ == "__main__":
    main()
