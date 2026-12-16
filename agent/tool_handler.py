"""Tool validation and execution handler for TicketPilot."""

from google.genai import types

from tools.order_tools import lookup_order_status

# Explicit allowlist of tools Gemini is permitted to invoke.
AVAILABLE_TOOLS = {
    "lookup_order_status": lookup_order_status,
}


def execute_tool_call(function_call) -> dict:
    """Validate and execute a function call requested by Gemini.

    Args:
        function_call: A Gemini FunctionCall object with `name` and `args`.

    Returns:
        A dictionary containing either the tool's output or a structured error.
    """
    tool_name = getattr(function_call, "name", None)
    raw_args = getattr(function_call, "args", None)

    if not isinstance(tool_name, str) or tool_name not in AVAILABLE_TOOLS:
        return {
            "found": False,
            "error": f"Unknown or unsupported tool: '{tool_name}'.",
        }

    if raw_args is None:
        args = {}
    elif isinstance(raw_args, dict):
        args = raw_args
    else:
        return {
            "found": False,
            "error": "Invalid tool arguments. Expected a dictionary of arguments.",
        }

    if tool_name == "lookup_order_status":
        if "order_id" not in args or not isinstance(args["order_id"], str):
            return {
                "found": False,
                "error": "Missing or invalid 'order_id' argument. Expected a string.",
            }
        if not args["order_id"].strip():
            return {
                "found": False,
                "error": "The 'order_id' argument cannot be empty.",
            }

        try:
            return AVAILABLE_TOOLS[tool_name](order_id=args["order_id"])
        except Exception as error:
            return {
                "found": False,
                "error": f"Tool execution failed: {error}",
            }

    return {
        "found": False,
        "error": f"No handler configured for tool: '{tool_name}'.",
    }


def build_function_response_part(
    function_call,
    tool_result: dict,
) -> types.Part:
    """Wrap a Python tool result into a Gemini FunctionResponse Part."""
    tool_name = getattr(function_call, "name", None)
    if not isinstance(tool_name, str) or not tool_name.strip():
        tool_name = "unknown_tool"

    call_id = getattr(function_call, "id", None)
    response_payload = (
        tool_result if isinstance(tool_result, dict) else {"result": tool_result}
    )

    return types.Part.from_function_response(
        name=tool_name,
        response=response_payload,
        id=call_id,
    )


def handle_function_call(function_call) -> tuple[dict, types.Part]:
    """Execute a Gemini function call and build its FunctionResponse Part."""
    tool_result = execute_tool_call(function_call)
    response_part = build_function_response_part(function_call, tool_result)
    return tool_result, response_part
