"""Exit non-zero when a release barrier fails. No model and no LangSmith."""

import subprocess
from datetime import date
from pathlib import Path

from api.recommendation.store import load_feed_catalog, load_seed
from evals.release_experiment import (
    GOLDEN_CASES,
    _QuietDataset,
    execute_case,
    run_release_experiment,
    vps_update_allowed,
)


def main() -> None:
    load_seed()
    catalog = load_feed_catalog()
    root = Path(__file__).resolve().parents[1]
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    result = run_release_experiment(
        commit=commit,
        cases=GOLDEN_CASES,
        run_case=lambda case: execute_case(case, catalog=catalog),
        dataset=_QuietDataset(),
        release_log=None,
        on_date=date.today(),
        catalog=catalog,
    )
    print(
        f"commit={commit} passed={result.passed} "
        f"vps_update={vps_update_allowed(result.passed)}"
    )
    if not result.passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
