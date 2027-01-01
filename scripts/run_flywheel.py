import argparse

from dotenv import load_dotenv

from flywheel.capture import load_candidate_misses
from flywheel.curate import promote_misses_to_dataset
from flywheel.experiment import run_flywheel_experiment
from flywheel.regression_sync import export_flagged_traces_to_goldens

load_dotenv()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--dataset-name", default="prod-regression-flywheel-v1")
    parser.add_argument("--owasp-edition", default="2025")
    parser.add_argument("--sync-traces", action="store_true")
    args = parser.parse_args()

    misses = load_candidate_misses()
    dataset_name = promote_misses_to_dataset(
        misses,
        dataset_name=args.dataset_name,
        owasp_edition=args.owasp_edition,
    )

    result = run_flywheel_experiment(dataset_name=dataset_name, run_name=args.run_name)
    print(result.format())

    if args.sync_traces:
        exported = export_flagged_traces_to_goldens()
        print(f"Exported {len(exported)} regression cases to datasets/regressed_goldens.json")


if __name__ == "__main__":
    main()
