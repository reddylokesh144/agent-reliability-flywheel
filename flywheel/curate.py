from langfuse import get_client


def promote_misses_to_dataset(
    misses: list[dict],
    dataset_name: str = "prod-regression-flywheel-v1",
    owasp_edition: str = "2025",
) -> str:
    """Create or reuse a Langfuse dataset and upload curated production misses."""
    client = get_client()

    try:
        client.create_dataset(
            name=dataset_name,
            description="Production misses promoted for regression and HITL review",
            metadata={"stage": "curated_golden", "owasp_edition": owasp_edition},
        )
    except Exception as exc:
        msg = str(exc).lower()
        if "already exists" not in msg and "duplicate" not in msg:
            raise

    for row in misses:
        edition = row.get("owasp_edition", owasp_edition)
        client.create_dataset_item(
            dataset_name=dataset_name,
            id=row["id"],
            input={"prompt": row["input"], "failure_tag": row["failure_tag"]},
            expected_output={"expected_output": row["expected_output"]},
            metadata={
                "failure_tag": row["failure_tag"],
                "owasp_edition": edition,
                "source": "production_miss",
            },
        )

    client.flush()
    return dataset_name
