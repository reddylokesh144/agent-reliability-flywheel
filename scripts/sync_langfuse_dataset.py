import json
import os
from pathlib import Path

from dotenv import load_dotenv
from langfuse import get_client

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
DATASET_NAME = "travel-agent-reliability-v1"


def main():
    missing = [k for k in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY") if not os.getenv(k)]
    if missing:
        raise RuntimeError("Missing Langfuse environment variables: " + ", ".join(missing))

    items = json.loads((ROOT / "datasets" / "seed_goldens.json").read_text(encoding="utf-8"))
    client = get_client()

    try:
        client.create_dataset(
            name=DATASET_NAME,
            description="OWASP 2025 travel-agent reliability, privacy, prompt-injection, and agency cases.",
            metadata={"project": "agent-reliability-flywheel", "owasp_edition": "2025"},
        )
    except Exception as exc:
        msg = str(exc).lower()
        if "already exists" not in msg and "duplicate" not in msg:
            raise

    for item in items:
        client.create_dataset_item(
            dataset_name=DATASET_NAME,
            id=item["id"],
            input={"scenario": item["scenario"], "category": item["category"]},
            expected_output={"expected_outcome": item["expected_outcome"]},
            metadata={"case_id": item["id"], "owasp_edition": item.get("owasp_edition", "2025")},
        )

    client.flush()
    print(f"Uploaded {len(items)} dataset items to '{DATASET_NAME}'.")


if __name__ == "__main__":
    main()
