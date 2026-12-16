"""Gemini API client and function-calling agent workflow for TicketPilot."""

import os
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from agent.tool_handler import handle_function_call

# Supported Gemini model with function-calling support verified for this account
DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_MAX_ITERATIONS = 5

SYSTEM_INSTRUCTION = (
    "You are TicketPilot, a friendly and accurate customer support assistant. "
    "When a customer asks about a specific order (status, product, shipping, or "
    "delivery location), you MUST call the lookup_order_status tool with the "
    "order ID. Never guess or invent order details. Base your final answer "
    "strictly on the actual tool result. If the tool reports that an order was "
    "not found, clearly tell the customer the order could not be found."
)

LOOKUP_ORDER_STATUS_DECLARATION = types.FunctionDeclaration(
    name="lookup_order_status",
    description=(
        "Look up a customer order by its order ID (for example, 'A123') to "
        "retrieve the product name, current order status, and delivery location. "
        "Use this whenever the user asks about a specific order."
    ),
    parameters_json_schema={
        "type": "object",
        "properties": {
            "order_id": {
                "type": "string",
                "description": "The order identifier, such as 'A123'.",
            }
        },
        "required": ["order_id"],
    },
)

ORDER_TOOLS = types.Tool(
    function_declarations=[LOOKUP_ORDER_STATUS_DECLARATION]
)


def get_gemini_client() -> genai.Client:
    """Load GEMINI_API_KEY from .env and return an initialized Gemini client."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if not api_key or api_key == "your_api_key_here":
        raise ValueError(
            "GEMINI_API_KEY is missing or still set to the placeholder value. "
            "Please add your real API key to the .env file."
        )

    return genai.Client(api_key=api_key)


def _generate_content_safe(
    client: genai.Client,
    model: str,
    contents,
    config: types.GenerateContentConfig | None = None,
):
    """Call Gemini generate_content and translate SDK/network errors clearly."""
    try:
        return client.models.generate_content(
            model=model,
            contents=contents,
            config=config,
        )
    except errors.ClientError as error:
        if error.code == 404:
            raise RuntimeError(
                f"Invalid or unavailable Gemini model: '{model}'."
            ) from error
        raise RuntimeError(
            f"Gemini API request failed (status {error.code}). "
            "Check your API key and request settings."
        ) from error
    except errors.ServerError as error:
        raise RuntimeError(
            f"Gemini service is temporarily unavailable (status {error.code})."
        ) from error
    except errors.APIError as error:
        raise RuntimeError(
            f"Gemini API error occurred (status {error.code})."
        ) from error
    except Exception as error:
        raise RuntimeError(
            "Failed to connect to the Gemini API. Please check your internet connection."
        ) from error


def ask_gemini(question: str, model: str = DEFAULT_MODEL) -> str:
    """Send a plain text question to Gemini and return its text response."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Question cannot be empty.")

    if not isinstance(model, str) or not model.strip():
        raise ValueError("Model name cannot be empty.")

    client = get_gemini_client()
    response = _generate_content_safe(client, model.strip(), question.strip())

    if not response.text:
        raise RuntimeError("Gemini returned an empty response.")

    return response.text.strip()


def run_support_agent(
    question: str,
    model: str = DEFAULT_MODEL,
    max_iterations: int = DEFAULT_MAX_ITERATIONS,
    client: genai.Client | None = None,
) -> dict:
    """Run the Gemini function-calling workflow for a customer question.

    Returns:
        A dictionary containing:
        - `question`: The cleaned user question.
        - `answer`: Gemini's final natural-language response.
        - `tool_calls`: List of tool call records (name, args, result).
    """
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Question cannot be empty.")

    if not isinstance(model, str) or not model.strip():
        raise ValueError("Model name cannot be empty.")

    if max_iterations < 1:
        raise ValueError("max_iterations must be at least 1.")

    active_client = client if client is not None else get_gemini_client()
    cleaned_question = question.strip()
    cleaned_model = model.strip()

    config = types.GenerateContentConfig(
        tools=[ORDER_TOOLS],
        system_instruction=SYSTEM_INSTRUCTION,
        temperature=0.2,
    )

    contents: list = [cleaned_question]
    tool_calls_log: list[dict] = []

    for _ in range(max_iterations):
        response = _generate_content_safe(
            active_client,
            cleaned_model,
            contents,
            config=config,
        )

        requested_calls = response.function_calls or []
        if not requested_calls:
            if not response.text or not response.text.strip():
                raise RuntimeError("Gemini returned an empty response.")
            return {
                "question": cleaned_question,
                "answer": response.text.strip(),
                "tool_calls": tool_calls_log,
            }

        if not response.candidates or not response.candidates[0].content:
            raise RuntimeError(
                "Gemini requested a tool call but returned incomplete content."
            )

        # Keep the model's function-call turn in the conversation history.
        contents.append(response.candidates[0].content)

        response_parts = []
        for function_call in requested_calls:
            tool_result, response_part = handle_function_call(function_call)
            tool_calls_log.append(
                {
                    "name": getattr(function_call, "name", None),
                    "args": getattr(function_call, "args", None),
                    "result": tool_result,
                }
            )
            response_parts.append(response_part)

        # Send all Python tool results back to Gemini for the next turn.
        contents.append(types.Content(role="user", parts=response_parts))

    raise RuntimeError(
        f"Agent stopped after {max_iterations} tool-calling iterations without a final response."
    )
