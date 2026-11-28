"""A commit publishes only when its own experiment passed and the seed is the large catalog."""

import pytest

from evals.release_experiment import vps_update_allowed
from evals.release_gate import catalog_publishes, main, release_allowed

PASSING_LOG = """
## Earlier experiments

| Commit | Date | Service area | Filter | Count | Citations | Sensitive wording | Fundamentação | Deployed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| aaaa | 2026-11-24 | pass | pass | pass | pass | pass | 0.99 | yes |

## Experiments

| Commit | Date | Service area | Filter | Count | Absence sentence | Deployed |
| --- | --- | --- | --- | --- | --- | --- |
| bbbb | 2026-11-27 | pass | pass | pass | pass | yes |
| cccc | 2026-11-27 | pass | fail | pass | pass | no |
"""

LARGE_RESTAURANTS = "restaurant_id\n" + "\n".join(str(i) for i in range(1, 121)) + "\n"
SMALL_RESTAURANTS = "restaurant_id\n" + "\n".join(str(i) for i in range(1, 31)) + "\n"
CUISINES = "restaurant_id,cuisine\n" + "\n".join(f"1,c{i}" for i in range(24)) + "\n"
GOLDEN = "expected_restaurant_ids=(56, 13, 23, 51, 102)\n"
OLD_GOLDEN = "expected_restaurant_ids=(1, 2, 3)\n"


def test_a_thirty_restaurant_seed_does_not_publish():
    assert catalog_publishes(30, 24, {1, 2, 3}) is False
    assert vps_update_allowed(True, seed_publishes=catalog_publishes(30, 24, {1, 2, 3})) is False


def test_the_regenerated_seed_may_publish():
    assert catalog_publishes(120, 24, {56, 102}) is True


def test_a_green_experiment_for_another_commit_does_not_release_this_one():
    assert release_allowed("bbbb", PASSING_LOG, LARGE_RESTAURANTS, CUISINES, GOLDEN) is True
    assert release_allowed("aaaa", PASSING_LOG, LARGE_RESTAURANTS, CUISINES, GOLDEN) is False
    assert release_allowed("dddd", PASSING_LOG, LARGE_RESTAURANTS, CUISINES, GOLDEN) is False


def test_the_gate_rejects_a_commit_that_is_not_a_full_sha():
    with pytest.raises(SystemExit):
        main(["not-a-sha"])


def test_a_failed_barrier_blocks_the_release_without_reading_fundamentacao():
    judged = PASSING_LOG.replace(
        "| Absence sentence | Deployed |",
        "| Absence sentence | Fundamentação | Deployed |",
    ).replace("| pass | yes |", "| pass | 0.10 | yes |", 1)
    assert release_allowed("bbbb", judged, LARGE_RESTAURANTS, CUISINES, GOLDEN) is True
    assert release_allowed("cccc", PASSING_LOG, LARGE_RESTAURANTS, CUISINES, GOLDEN) is False
    assert release_allowed("bbbb", PASSING_LOG, SMALL_RESTAURANTS, CUISINES, GOLDEN) is False
    assert release_allowed("bbbb", PASSING_LOG, LARGE_RESTAURANTS, CUISINES, OLD_GOLDEN) is False
