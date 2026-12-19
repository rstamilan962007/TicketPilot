"""Tool validation and execution handler for TicketPilot."""

from google.genai import types

from tools.order_tools import check_refund_eligibility, lookup_order_status
from tools.triage_tools import classify_ticket_category, escalate_to_human

# Explicit allowlist of tools Gemini is permitted to invoke.
AVAILABLE_TOOLS = {
    "lookup_order_status": lookup_order_status,
    "classify_ticket_category": classify_ticket_category,
    "check_refund_eligibility": check_refund_eligibility,
    "escalate_to_human": escalate_to_human,
}

# Mapping of tool name -> (required_arg_name, allow_empty_string).
_TOOL_ARG_SPECS = {
    "lookup_order_status": ("order_id", False),
    "check_refund_eligibility": ("order_id", False),
    "classify_ticket_category": ("text", True),
    "escalate_to_human": ("reason", False),
}


def execute_tool_call(function_call) -> dict | str:
    """Validate and execute a function call requested by Gemini.

    Args:
        function_call: A Gemini FunctionCall object with `name` and `args`.

    Returns:
        The tool output (dict or str), or a structured error dict.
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

    spec = _TOOL_ARG_SPECS.get(tool_name)
    if spec is None:
        return {
            "found": False,
            "error": f"No handler configured for tool: '{tool_name}'.",
        }

    arg_name, allow_empty = spec
    if arg_name not in args or not isinstance(args[arg_name], str):
        return {
            "found": False,
            "error": f"Missing or invalid '{arg_name}' argument. Expected a string.",
        }

    if not allow_empty and not args[arg_name].strip():
        return {
            "found": False,
            "error": f"The '{arg_name}' argument cannot be empty.",
        }

    try:
        return AVAILABLE_TOOLS[tool_name](**{arg_name: args[arg_name]})
    except Exception as error:
        return {
            "found": False,
            "error": f"Tool execution failed: {error}",
        }


def build_function_response_part(
    function_call,
    tool_result: dict | str,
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


def handle_function_call(function_call) -> tuple[dict | str, types.Part]:
    """Execute a Gemini function call and build its FunctionResponse Part."""
    tool_result = execute_tool_call(function_call)
    response_part = build_function_response_part(function_call, tool_result)
    return tool_result, response_part
