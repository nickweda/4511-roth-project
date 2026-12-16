# Checkpoint 2 — twelve-case research package

December 8, 2026. Review branch; not merged into main.

- [English report](Checkpoint2_Report.html)
- [Winner and runner-up margins](winner_runner_up.csv): 12 cases, dollar and percentage margins over second place.
- [James update draft](James_checkpoint2_update_DRAFT.txt): not sent.
- [Restore complete package](restore_checkpoint2.py): checksum-verified archive containing 36 annual ledgers, all comparison results, selected tax checks, tests, assumptions, and executable extension code at its proper repository paths.

Browser file uploads were unavailable. The package is stored as a self-contained Python restore script using only the standard library; it writes files and does not install or run the model. To restore into this repository, review the script and run from the repository root:

```sh
python3 reports/checkpoint2/restore_checkpoint2.py --destination . --overwrite
python3 -m venv .venv
.venv/bin/pip install -e '.[test]'
.venv/bin/python -m pytest -q
.venv/bin/python scripts/prepare_checkpoint2.py
.venv/bin/python scripts/checkpoint2_sensitivity.py
```

`--overwrite` replaces differing files included in the archive (including the root README). To inspect without replacing files, omit both options; this restores to `checkpoint2-restored/`. The employer workbook and original core/configuration files are already in this branch and are required to run the extension. The ZIP itself is also written under reports/checkpoint2 on restoration.

Results: Convert leads in A/C/D, Gift in B, within the tested finite policy set. No global optimality is claimed. The full suite passes 141 tests; selected independent formula checks pass 621/621. Both same-controls sensitivities preserve the leading pathways, without reoptimization. Full independent federal/heir tax replay and tax-professional review remain open. See the report for the difference between the older Household A search and this common-design twelve-case baseline.
