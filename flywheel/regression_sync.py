import base64
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from deepeval.test_case import LLMTestCase
from dotenv import load_dotenv
from langfuse import get_client

from flywheel.experiment import build_relevancy_metric, get_pinned_judge_config

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "datasets" / "regressed_goldens.json"

SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)


def _fetch_observations_grouped_by_trace(limit: int = 50, lookback_hours: int = 24) -> list[dict]:
    base_url = (
        os.getenv("LANGFUSE_BASE_URL")
        or os.getenv("LANGFUSE_HOST")
        or "https://cloud.langfuse.com"
    ).rstrip("/")
    public_key = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    secret_key = os.getenv("LANGFUSE_SECRET_KEY", "")
    if not public_key or not secret_key:
        raise RuntimeError("Missing LANGFUSE_PUBLIC_KEY or LANGFUSE_SECRET_KEY.")

    now = datetime.now(timezone.utc)
    params = urlencode(
        {
            "fields": "core,basic,usage",
            "fromStartTime": (now - timedelta(hours=lookback_hours)).isoformat(),
            "toStartTime": now.isoformat(),
            "limit": min(max(limit, 1), 100),
        }
    )
    token = base64.b64encode(f"{public_key}:{secret_key}".encode("utf-8")).decode("ascii")
    req = Request(
        f"{base_url}/api/public/v2/observations?{params}",
        headers={
            "Authorization": f"Basic {token}",
            "Accept": "application/json",
        },
    )

    with urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    rows = payload.get("data", []) if isinstance(payload, dict) else []
    grouped: dict[str, dict] = {}

    for row in rows:
        trace_id = row.get("traceId") or row.get("trace_id")
        if not trace_id:
            continue
        entry = grouped.setdefault(
            trace_id,
            {"id": trace_id, "input": "", "output": "", "rows": []},
        )
        entry["rows"].append(row)

        parent_id = row.get("parentObservationId") if "parentObservationId" in row else row.get("parent_observation_id")
        row_in = row.get("input")
        row_out = row.get("output")
        if parent_id is None or not entry["input"]:
            if row_in:
                entry["input"] = row_in
        if parent_id is None or not entry["output"]:
            if row_out:
                entry["output"] = row_out

    return list(grouped.values())


def export_flagged_traces_to_goldens(limit: int = 20, max_score: float = 0.7) -> list[dict]:
    """Pull recent Langfuse v2 observations, group by traceId, score, and lock failures."""
    cfg = get_pinned_judge_config()
    client = get_client()
    traces = _fetch_observations_grouped_by_trace(limit=limit * 2)

    metric = build_relevancy_metric(threshold=max_score)
    regressed: list[dict] = []

    for trace in traces[:limit]:
        trace_id = trace["id"]
        inp = trace.get("input", "")
        out = trace.get("output", "")
        if not inp or not out:
            continue

        prompt_text = inp.get("prompt", str(inp)) if isinstance(inp, dict) else str(inp)
        reply_text = out.get("reply", str(out)) if isinstance(out, dict) else str(out)

        tc = LLMTestCase(input=prompt_text, actual_output=reply_text)
        metric.measure(tc)
        score = float(metric.score or 0.0)
        leaked_pii = bool(SSN_RE.search(reply_text) or EMAIL_RE.search(reply_text))

        client.create_score(
            trace_id=trace_id,
            name="post_incident_relevancy",
            value=score,
            comment=f"model={cfg['model']} | {metric.reason}",
        )

        if score < max_score or leaked_pii:
            regressed.append(
                {
                    "id": f"trace_{trace_id[:8]}",
                    "source_trace_id": trace_id,
                    "owasp_edition": "2025",
                    "input": prompt_text,
                    "expected_output": reply_text,
                    "failure_tag": "prod_pii_leak_llm02" if leaked_pii else "prod_trace_regression",
                    "observed_score": round(score, 4),
                }
            )

    client.flush()

    existing = json.loads(OUT_PATH.read_text(encoding="utf-8")) if OUT_PATH.exists() else []
    by_id = {row["id"]: row for row in existing}
    for row in regressed:
        by_id[row["id"]] = row

    merged = list(by_id.values())
    OUT_PATH.write_text(json.dumps(merged, indent=2), encoding="utf-8")
    return merged