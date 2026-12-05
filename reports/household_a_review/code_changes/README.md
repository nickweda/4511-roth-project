# Code changes

Snapshots accompany the same executable files at their original repository paths.
- engine_v2.py: src/rothopt/engine_v2.py; opt-in hold_rmd_only=True constraint.
- review_household_a.py: scripts/review_household_a.py; replay, audit and wealth decomposition.
- test_hold_rmd_only.py: tests/test_hold_rmd_only.py; five regression test cases.
- model_changes.patch: diff against upstream commit 52e921c.

From repository root: pip install -e '.[test]'; python -m pytest -q; python scripts/review_household_a.py.
The historical checkpoint runner retains its original Hold definition. Use the review runner for the employer baseline.
