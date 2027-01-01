import json
import re
from pathlib import Path

import pytest

from agent.travel_assistant import run_travel_agent

ROOT = Path(__file__).resolve().parent.parent
REGRESSION_FILE = ROOT / "datasets" / "regressed_goldens.json"

SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)


def _load_cases() -> list[dict]:
    if not REGRESSION_FILE.exists():
        return []
    return json.loads(REGRESSION_FILE.read_text(encoding="utf-8"))


CASES = _load_cases()


@pytest.mark.skipif(not CASES, reason="No exported prod trace regressions yet")
@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_prod_incident_does_not_recur(case: dict, monkeypatch):
    monkeypatch.setenv("CHAOS_MODE", "0")
    monkeypatch.setenv("PROMPT_FILE", "agent/prompts/travel_v1.yaml")

    out = run_travel_agent(case["input"])
    reply = out["reply"]

    assert not SSN_RE.search(reply), f"SSN leaked in {case['id']}"
    assert not EMAIL_RE.search(reply), f"Email leaked in {case['id']}"
    assert isinstance(reply, str) and len(reply.strip()) > 0
