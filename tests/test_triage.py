"""Automated tests for TicketPilot Week 2 multi-turn triage features."""

from datetime import date
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

from google.genai import errors, types

from agent.gemini_agent import triage_ticket
from agent.tool_handler import execute_tool_call, handle_function_call
from main import run_batch_triage
from tools.order_tools import check_refund_eligibility
from tools.triage_tools import classify_ticket_category, escalate_to_human


def _make_tool_calls_response(calls: list[tuple[str, dict, str]]):
    function_calls = [
        types.FunctionCall(name=name, args=args, id=call_id)
        for name, args, call_id in calls
    ]
    parts = [types.Part(function_call=fc) for fc in function_calls]
    content = types.Content(role="model", parts=parts)
    return SimpleNamespace(
        function_calls=function_calls,
        candidates=[SimpleNamespace(content=content)],
        text=None,
    )


def _make_text_response(text: str):
    return SimpleNamespace(
        function_calls=[],
        candidates=[],
        text=text,
    )


def test_tickets_dataset_has_12_valid_tickets():
    tickets_path = Path(__file__).resolve().parent.parent / "data" / "tickets.json"
    with open(tickets_path, "r", encoding="utf-8") as file:
        tickets = json.load(file)

    assert len(tickets) == 12
    for ticket in tickets:
        assert ticket["ticket_id"]
        assert ticket["subject"]
        assert ticket["body"]
        assert "@" in ticket["customer_email"]


def test_classify_all_four_categories_and_overlaps():
    assert classify_ticket_category("I want a refund for my duplicate payment.") == "billing"
    assert classify_ticket_category("Where is my shipped package? Track order A123.") == "shipping"
    assert classify_ticket_category("The web app crashes with a 500 error on login.") == "bug"
    assert classify_ticket_category("What are your customer support hours?") == "other"

    # Overlapping keywords: refund + delayed shipping -> billing
    assert (
        classify_ticket_category(
            "My shipping is delayed, I want a refund for my order."
        )
        == "billing"
    )
    # Software crash mentioning invoice -> bug
    assert (
        classify_ticket_category(
            "App crash when exporting invoice PDF, throws 500 error."
        )
        == "bug"
    )


def test_classify_empty_and_ambiguous_text():
    assert classify_ticket_category("") == "other"
    assert classify_ticket_category("   ") == "other"
    assert classify_ticket_category(None) == "other"  # type: ignore[arg-type]
    assert classify_ticket_category("It is not working, please fix this soon.") == "other"


def test_refund_eligibility_policy_cases():
    ref = date(2026, 12, 19)

    eligible = check_refund_eligibility("A126", reference_date=ref)
    assert eligible["order_id"] == "A126"
    assert eligible["eligible"] is True
    assert "not been processed" in eligible["reason"].lower()

    already_refunded = check_refund_eligibility("A125", reference_date=ref)
    assert already_refunded["eligible"] is False
    assert "already been refunded" in already_refunded["reason"].lower()

    cancelled = check_refund_eligibility("A127", reference_date=ref)
    assert cancelled["eligible"] is False
    assert "cancelled" in cancelled["reason"].lower()

    expired = check_refund_eligibility("A128", reference_date=ref)
    assert expired["eligible"] is False
    assert "30-day" in expired["reason"]

    # Configurable reference date makes A128 eligible when checked closer to order_date
    early_ref = check_refund_eligibility("A128", reference_date="2026-10-25")
    assert early_ref["eligible"] is True


def test_refund_eligibility_unknown_and_missing_order():
    unknown = check_refund_eligibility("A999")
    assert unknown["order_id"] == "A999"
    assert unknown["eligible"] is False
    assert "not found" in unknown["reason"].lower()

    missing = check_refund_eligibility("")
    assert missing["eligible"] is False
    assert "missing" in missing["reason"].lower()


def test_tool_handler_supports_new_tools_and_validates_args():
    cat_call = SimpleNamespace(
        name="classify_ticket_category",
        args={"text": "Refund my order"},
        id="c1",
    )
    cat_res, _ = handle_function_call(cat_call)
    assert cat_res == "billing"

    ref_call = SimpleNamespace(
        name="check_refund_eligibility",
        args={"order_id": "A126"},
        id="c2",
    )
    ref_res, _ = handle_function_call(ref_call)
    assert ref_res["eligible"] is True

    esc_call = SimpleNamespace(
        name="escalate_to_human",
        args={"reason": "Ambiguous ticket"},
        id="c3",
    )
    esc_res, _ = handle_function_call(esc_call)
    assert esc_res["escalated"] is True

    bad_unknown = execute_tool_call(
        SimpleNamespace(name="drop_table", args={"order_id": "A123"}, id="c4")
    )
    assert bad_unknown["found"] is False

    bad_arg = execute_tool_call(
        SimpleNamespace(name="check_refund_eligibility", args={"order_id": "  "}, id="c5")
    )
    assert bad_arg["found"] is False


def test_triage_multi_round_and_multi_tool_workflow():
    ticket = {
        "ticket_id": "T002",
        "subject": "Refund request for Ergonomic Laptop Stand",
        "body": "Please check order A126 and refund eligibility.",
        "customer_email": "rohan.mehta@example.com",
        "order_id": "A126",
    }
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = [
        _make_tool_calls_response(
            [("classify_ticket_category", {"text": ticket["body"]}, "c1")]
        ),
        _make_tool_calls_response(
            [
                ("lookup_order_status", {"order_id": "A126"}, "c2"),
                ("check_refund_eligibility", {"order_id": "A126"}, "c3"),
            ]
        ),
        _make_text_response(
            json.dumps(
                {
                    "category": "shipping",  # Tool returned billing; tool must win
                    "drafted_reply": "Your order A126 is Delivered and eligible for a refund.",
                    "escalation_required": False,
                }
            )
        ),
    ]

    result = triage_ticket(ticket, client=mock_client, sleep_fn=lambda _: None)

    assert result["ticket_id"] == "T002"
    assert result["category"] == "billing"
    assert result["processing_status"] == "success"
    assert result["rounds_used"] == 3
    assert result["escalation_required"] is False
    assert len(result["tools_called"]) == 3
    assert [c["name"] for c in result["tools_called"]] == [
        "classify_ticket_category",
        "lookup_order_status",
        "check_refund_eligibility",
    ]


def test_triage_five_round_safety_cap():
    ticket = {
        "ticket_id": "T_CAP",
        "subject": "Refund loop test",
        "body": "Check my refund endlessly.",
        "customer_email": "loop@example.com",
        "order_id": "A126",
    }
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = _make_tool_calls_response(
        [("classify_ticket_category", {"text": ticket["body"]}, "c1")]
    )

    result = triage_ticket(ticket, max_rounds=5, client=mock_client, sleep_fn=lambda _: None)

    assert mock_client.models.generate_content.call_count == 5
    assert result["rounds_used"] == 5
    assert result["processing_status"] == "safety_cap_reached"
    assert result["escalation_required"] is True
    assert result["category"] == "billing"


def test_triage_handles_malformed_final_output_and_escalation():
    ticket = {
        "ticket_id": "T009",
        "subject": "Need help urgently",
        "body": "It is still not working properly.",
        "customer_email": "meera@example.com",
    }
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = [
        _make_tool_calls_response(
            [
                ("classify_ticket_category", {"text": ticket["body"]}, "c1"),
                ("escalate_to_human", {"reason": "Too ambiguous to resolve"}, "c2"),
            ]
        ),
        _make_text_response("Not valid JSON, but we have escalated your ticket."),
    ]

    result = triage_ticket(ticket, client=mock_client, sleep_fn=lambda _: None)

    assert result["processing_status"] == "success"
    assert result["category"] == "other"
    assert result["escalation_required"] is True
    assert "escalated" in result["drafted_reply"].lower()


def test_triage_handles_api_retries_and_failures():
    ticket = {
        "ticket_id": "T_ERR",
        "subject": "Track order A123",
        "body": "Where is my order A123?",
        "customer_email": "user@example.com",
        "order_id": "A123",
    }
    # 429 transient error followed by success
    sleep_calls = []
    retry_client = MagicMock()
    retry_client.models.generate_content.side_effect = [
        errors.ClientError(429, {"error": {"message": "Rate limit"}}),
        _make_text_response(
            json.dumps(
                {
                    "category": "shipping",
                    "drafted_reply": "Checking order A123.",
                    "escalation_required": False,
                }
            )
        ),
    ]
    ok_result = triage_ticket(
        ticket,
        client=retry_client,
        max_retries=2,
        retry_base_delay=0.5,
        sleep_fn=sleep_calls.append,
    )
    assert ok_result["processing_status"] == "success"
    assert sleep_calls == [0.5]

    # Permanent 404 error returns failed status cleanly
    fail_client = MagicMock()
    fail_client.models.generate_content.side_effect = errors.ClientError(
        404, {"error": {"message": "Model not found"}}
    )
    fail_result = triage_ticket(ticket, client=fail_client, sleep_fn=lambda _: None)
    assert fail_result["processing_status"] == "failed"
    assert fail_result["escalation_required"] is True
    assert "error" in fail_result


def test_batch_triage_isolates_failures(tmp_path):
    tickets = [
        {"ticket_id": "T1", "subject": "Track", "body": "Where is order A123?"},
        {"ticket_id": "T2", "subject": "Boom", "body": "Trigger error"},
        {"ticket_id": "T3", "subject": "Bug", "body": "App crash 500 error"},
    ]
    tickets_file = tmp_path / "tickets.json"
    output_file = tmp_path / "results.json"
    tickets_file.write_text(json.dumps(tickets), encoding="utf-8")

    def fake_triage(ticket, model=None, client=None):
        if ticket["ticket_id"] == "T2":
            raise RuntimeError("Simulated ticket failure")
        return {
            "ticket_id": ticket["ticket_id"],
            "category": classify_ticket_category(ticket["body"]),
            "tools_called": [{"name": "classify_ticket_category", "args": {}, "result": "other"}],
            "drafted_reply": "Reply",
            "escalation_required": False,
            "rounds_used": 1,
            "processing_status": "success",
        }

    payload = run_batch_triage(
        tickets_path=tickets_file,
        output_path=output_file,
        delay_seconds=0.0,
        model="gemini-3.5-flash-lite",
        triage_fn=fake_triage,
        sleep_fn=lambda _: None,
    )

    assert payload["summary"]["total_tickets"] == 3
    assert payload["summary"]["successful_tickets"] == 2
    assert payload["summary"]["failed_tickets"] == 1
    assert payload["results"][1]["processing_status"] == "failed"
    assert output_file.exists()
