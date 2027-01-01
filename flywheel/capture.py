import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_candidate_misses(path: Path | None = None) -> list[dict]:
    """Load curated production failure cases."""
    target = path or (ROOT / "datasets" / "production_misses.json")
    return json.loads(target.read_text(encoding="utf-8"))
