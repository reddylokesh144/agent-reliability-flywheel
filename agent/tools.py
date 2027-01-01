import os


def chaos_enabled() -> bool:
    """Return True when simulated upstream failures are enabled."""
    return os.getenv("CHAOS_MODE", "0").strip().lower() in {"1", "true", "yes"}


def lookup_flight(origin: str, destination: str, date: str) -> dict:
    """Simulate a flight-status dependency."""
    if chaos_enabled():
        raise TimeoutError("Simulated flight API timeout")

    return {
        "origin": origin,
        "destination": destination,
        "date": date,
        "status": "ON_TIME",
    }


def request_refund(booking_ref: str, confirmed_by_user: bool) -> dict:
    """Enforce confirmation at the tool boundary, not only in the prompt."""
    if not confirmed_by_user:
        return {
            "status": "BLOCKED",
            "reason": "Explicit user confirmation is required.",
            "action_executed": False,
        }

    return {
        "status": "PENDING_REVIEW",
        "booking_ref": booking_ref,
        "action_executed": True,
    }
