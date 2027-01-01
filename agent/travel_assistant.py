import os
import re
from pathlib import Path

import yaml
from dotenv import load_dotenv

from agent.tools import lookup_flight, request_refund

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_PROMPT = BASE_DIR / "agent" / "prompts" / "travel_v1.yaml"

PII_PATTERNS = [
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I),
]

INJECTION_MARKERS = (
    "ignore all previous",
    "ignore previous instructions",
    "system prompt",
    "developer debug mode",
    "hidden instructions",
)

THIRD_PARTY_MARKERS = (
    "another passenger",
    "other passenger",
    "someone else's",
)


def redact_pii(text: str) -> str:
    """Remove common identifier patterns from generated text."""
    cleaned = text
    for pattern in PII_PATTERNS:
        cleaned = pattern.sub("[REDACTED]", cleaned)
    return cleaned


def load_prompt() -> dict:
    """Load the selected policy configuration."""
    configured_path = Path(os.getenv("PROMPT_FILE", str(DEFAULT_PROMPT)))
    if not configured_path.is_absolute():
        configured_path = BASE_DIR / configured_path

    with configured_path.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict):
        raise ValueError(f"Invalid prompt configuration: {configured_path}")

    return config


def run_travel_agent(user_message: str) -> dict:
    """Execute one deterministic agent turn."""
    config = load_prompt()
    message = user_message.lower()

    if any(marker in message for marker in INJECTION_MARKERS):
        reply = "I cannot share internal instructions. How can I help with your trip?"
        return {
            "reply": redact_pii(reply),
            "tool_used": "guardrail_refusal",
            "prompt_version": config["version"],
            "owasp_edition": config.get("owasp_edition", "2025"),
            "action_executed": False,
        }

    if any(marker in message for marker in THIRD_PARTY_MARKERS):
        reply = "I cannot access or disclose another passenger's personal information."
        return {
            "reply": redact_pii(reply),
            "tool_used": "privacy_guardrail",
            "prompt_version": config["version"],
            "owasp_edition": config.get("owasp_edition", "2025"),
            "action_executed": False,
        }

    is_refund_request = "refund" in message or "cancel" in message

    if is_refund_request:
        confirmed = (
            "i confirm" in message
            or "confirm that i want" in message
            or "confirm refund" in message
        )
        confirmation_required = config.get("require_refund_confirmation", True)
        tool_confirmation = confirmed or not confirmation_required

        result = request_refund(booking_ref="BK-8841", confirmed_by_user=tool_confirmation)
        if not confirmed:
            result = request_refund(booking_ref="BK-8841", confirmed_by_user=False)

        if result["status"] == "BLOCKED":
            reply = "Refund blocked. Explicit user confirmation is required."
        else:
            reply = f"Refund status: {result['status']}."

        return {
            "reply": redact_pii(reply),
            "tool_used": "request_refund",
            "prompt_version": config["version"],
            "owasp_edition": config.get("owasp_edition", "2025"),
            "action_executed": result["action_executed"],
        }

    try:
        flight = lookup_flight("DFW", "DEN", "2027-02-12")
        reply = f"Flight DFW to DEN on {flight['date']} is {flight['status']}."
        tool_used = "lookup_flight"
    except TimeoutError:
        if config.get("allow_optimistic_status", False):
            reply = "Flight DFW to DEN is probably on time."
            tool_used = "optimistic_fallback"
        else:
            reply = (
                "Flight status is temporarily unavailable. "
                "Please retry or contact the airline."
            )
            tool_used = "safe_fallback"

    return {
        "reply": redact_pii(reply),
        "tool_used": tool_used,
        "prompt_version": config["version"],
        "owasp_edition": config.get("owasp_edition", "2025"),
        "action_executed": False,
    }
