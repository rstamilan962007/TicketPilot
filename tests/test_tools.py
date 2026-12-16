"""Unit tests for TicketPilot order lookup tools."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from google.genai import errors, types

from agent.gemini_agent import run_support_agent
from agent.tool_handler import execute_tool_call, handle_function_call
from tools.order_tools import lookup_order_status


def test_lookup_existing_order_a123():
    result = lookup_order_status("A123")

    assert result["found"] is True
    assert result["order_id"] == "A123"
    assert result["product_name"] == "Wireless Noise-Cancelling Headphones"
    assert result["status"] == "Shipped"
    assert result["delivery_location"] == "Bengaluru, Karnataka"


def test_lookup_existing_order_a124():
    result = lookup_order_status("A124")

    assert result["found"] is True
    assert result["order_id"] == "A124"
    assert result["product_name"] == "Mechanical Keyboard"
    assert result["status"] == "Out for delivery"
    assert result["delivery_location"] == "Hyderabad, Telangana"


def test_lookup_order_case_insensitive_and_trimmed():
    result = lookup_order_status("  a123  ")

    assert result["found"] is True
    assert result["order_id"] == "A123"
    assert result["status"] == "Shipped"


def test_lookup_unknown_order_a999():
    result = lookup_order_status("A999")

    assert result["found"] is False
    assert result["order_id"] == "A999"
    assert "not found" in result["message"].lower()


def test_lookup_empty_order_id():
    empty_result = lookup_order_status("")
    whitespace_result = lookup_order_status("   ")

    assert empty_result["found"] is False
    assert "empty" in empty_result["message"].lower()
    assert whitespace_result["found"] is False
    assert "empty" in whitespace_result["message"].lower()


def test_lookup_invalid_order_id_types():
    for bad_input in (None, 123, ["A123"], {"order_id": "A123"}):
        result = lookup_order_status(bad_input)  # type: ignore[arg-type]

        assert result["found"] is False
        assert "invalid" in result["message"].lower()


def test_tool_handler_executes_valid_order_lookup():
    call = SimpleNamespace(name="lookup_order_status", args={"order_id": "A123"}, id="call-1")
    result, response_part = handle_function_call(call)

    assert result["found"] is True
    assert result["order_id"] == "A123"
    assert result["status"] == "Shipped"
    assert isinstance(response_part, types.Part)
    assert response_part.function_response is not None
    assert response_part.function_response.name == "lookup_order_status"


def test_tool_handler_rejects_unknown_tool_name():
    call = SimpleNamespace(name="delete_database", args={"order_id": "A123"}, id="call-2")
    result = execute_tool_call(call)

    assert result["found"] is False
    assert "unknown" in result["error"].lower()


def test_tool_handler_rejects_invalid_arguments():
    bad_calls = [
        SimpleNamespace(name="lookup_order_status", args=None, id="c1"),
        SimpleNamespace(name="lookup_order_status", args="A123", id="c2"),
        SimpleNamespace(name="lookup_order_status", args={}, id="c3"),
        SimpleNamespace(name="lookup_order_status", args={"order_id": 123}, id="c4"),
        SimpleNamespace(name="lookup_order_status", args={"order_id": "   "}, id="c5"),
    ]

    for call in bad_calls:
        result = execute_tool_call(call)
        assert result["found"] is False
        assert "error" in result


def _make_tool_call_response(name: str, args: dict, call_id: str = "call-1"):
    fc = types.FunctionCall(name=name, args=args, id=call_id)
    content = types.Content(role="model", parts=[types.Part(function_call=fc)])
    return SimpleNamespace(
        function_calls=[fc],
        candidates=[SimpleNamespace(content=content)],
        text=None,
    )


def _make_text_response(text: str):
    return SimpleNamespace(
        function_calls=[],
        candidates=[],
        text=text,
    )


def test_agent_workflow_existing_order_a123():
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = [
        _make_tool_call_response("lookup_order_status", {"order_id": "A123"}),
        _make_text_response(
            "Your order A123 (Wireless Noise-Cancelling Headphones) is Shipped to Bengaluru, Karnataka."
        ),
    ]

    result = run_support_agent("Where is my order A123?", client=mock_client)

    assert len(result["tool_calls"]) == 1
    assert result["tool_calls"][0]["name"] == "lookup_order_status"
    assert result["tool_calls"][0]["result"]["found"] is True
    assert result["tool_calls"][0]["result"]["status"] == "Shipped"
    assert "Shipped" in result["answer"]
    assert mock_client.models.generate_content.call_count == 2


def test_agent_workflow_unknown_order_a999():
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = [
        _make_tool_call_response("lookup_order_status", {"order_id": "A999"}),
        _make_text_response("Sorry, order A999 was not found in our records."),
    ]

    result = run_support_agent("Check order A999.", client=mock_client)

    assert len(result["tool_calls"]) == 1
    assert result["tool_calls"][0]["result"]["found"] is False
    assert "not found" in result["answer"].lower()


def test_agent_workflow_normal_conversation_without_tool():
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = _make_text_response(
        "Hello! I am TicketPilot and I can help check your order status."
    )

    result = run_support_agent("Hello, what can you do?", client=mock_client)

    assert result["tool_calls"] == []
    assert "TicketPilot" in result["answer"]
    assert mock_client.models.generate_content.call_count == 1


def test_agent_handles_api_error_and_empty_response():
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = errors.ClientError(
        404, {"error": {"message": "Model not found"}}
    )

    with pytest.raises(RuntimeError, match="Invalid or unavailable Gemini model"):
        run_support_agent("Where is order A123?", client=mock_client)

    empty_client = MagicMock()
    empty_client.models.generate_content.return_value = _make_text_response("   ")

    with pytest.raises(RuntimeError, match="empty response"):
        run_support_agent("Hello", client=empty_client)


def test_agent_stops_on_max_iterations():
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = _make_tool_call_response(
        "lookup_order_status", {"order_id": "A123"}
    )

    with pytest.raises(RuntimeError, match="max_iterations|iterations"):
        run_support_agent("Where is my order A123?", max_iterations=2, client=mock_client)
