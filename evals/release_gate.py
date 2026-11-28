"""Decide whether one commit may publish. The log row and the seed files are the source."""

import csv
import io
import re
import subprocess
import sys
from pathlib import Path

from evals.release_experiment import BARRIERS

PUBLISHABLE_RESTAURANTS = 120
PUBLISHABLE_CUISINES = 24
_COLUMNS = {
    "service area": "service_area",
    "filter": "applied_filter",
    "count": "count",
    "absence sentence": "absence_sentence",
}


def csv_data_rows(text: str) -> int:
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return 0
    return len(lines) - 1


def unique_cuisines(text: str) -> int:
    rows = csv.DictReader(io.StringIO(text))
    if rows.fieldnames is None or "cuisine" not in rows.fieldnames:
        return 0
    return len({row["cuisine"] for row in rows if row["cuisine"].strip()})


def golden_ids_from_source(source: str) -> set[int]:
    ids: set[int] = set()
    for match in re.finditer(r"expected_restaurant_ids=\(([^)]*)\)", source, re.S):
        ids.update(int(number) for number in re.findall(r"\d+", match.group(1)))
    return ids


def catalog_publishes(
    restaurant_count: int | None = None,
    cuisine_count: int | None = None,
    golden_restaurant_ids: set[int] | None = None,
) -> bool:
    """The thirty-restaurant catalog does not publish. The regenerated golden set does."""
    if restaurant_count is None or cuisine_count is None or golden_restaurant_ids is None:
        from api.recommendation.catalog import DATA
        from evals.release_experiment import GOLDEN_CASES

        if restaurant_count is None:
            restaurant_count = csv_data_rows((DATA / "restaurants.csv").read_text(encoding="utf-8"))
        if cuisine_count is None:
            cuisine_count = unique_cuisines(
                (DATA / "restaurant_cuisines.csv").read_text(encoding="utf-8")
            )
        if golden_restaurant_ids is None:
            golden_restaurant_ids = set()
            for case in GOLDEN_CASES:
                golden_restaurant_ids.update(case.expected_restaurant_ids)
    if not golden_restaurant_ids:
        return False
    highest = max(golden_restaurant_ids)
    return (
        restaurant_count == PUBLISHABLE_RESTAURANTS
        and cuisine_count == PUBLISHABLE_CUISINES
        and highest > 30
        and highest <= restaurant_count
    )


def experiment_barriers(log: str, commit: str) -> dict[str, str] | None:
    """The latest Experiments row for this commit. Earlier rows and Fundamentação are ignored."""
    if "## Experiments" not in log:
        return None
    section = log.split("## Experiments", 1)[1]
    table: list[list[str]] = []
    for line in section.splitlines():
        if line.startswith("## "):
            break
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        table.append(cells)
    if len(table) < 2:
        return None
    header = [cell.lower() for cell in table[0]]
    try:
        indexes = {key: header.index(label) for label, key in _COLUMNS.items()}
    except ValueError:
        return None
    found: dict[str, str] | None = None
    for cells in table[2:]:
        if not cells or cells[0] != commit:
            continue
        if any(index >= len(cells) for index in indexes.values()):
            continue
        found = {key: cells[index].lower() for key, index in indexes.items()}
    return found


def release_allowed(
    commit: str,
    log: str,
    restaurants_csv: str,
    cuisines_csv: str,
    golden_source: str,
) -> bool:
    barriers = experiment_barriers(log, commit)
    if barriers is None:
        return False
    if any(barriers[name] != "pass" for name in BARRIERS):
        return False
    return catalog_publishes(
        restaurant_count=csv_data_rows(restaurants_csv),
        cuisine_count=unique_cuisines(cuisines_csv),
        golden_restaurant_ids=golden_ids_from_source(golden_source),
    )


def _git_show(commit: str, path: str) -> str:
    root = Path(__file__).resolve().parents[1]
    return subprocess.check_output(
        ["git", "show", f"{commit}:{path}"],
        cwd=root,
        text=True,
    )


def main(argv: list[str] | None = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1 or re.fullmatch(r"[0-9a-f]{40}", args[0]) is None:
        raise SystemExit("usage: python -m evals.release_gate <full lowercase sha>")
    commit = args[0]
    root = Path(__file__).resolve().parents[1]
    log = (root / "docs" / "release-experiments.md").read_text(encoding="utf-8")
    allowed = release_allowed(
        commit,
        log,
        _git_show(commit, "data/restaurants.csv"),
        _git_show(commit, "data/restaurant_cuisines.csv"),
        _git_show(commit, "evals/release_experiment.py"),
    )
    print(f"commit={commit} publish={allowed}")
    if not allowed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
