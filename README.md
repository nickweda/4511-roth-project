# Roth strategy model — optimization research

## Current findings and fast screening (December 13 update)

Start with [current findings](reports/optimization/Current_Findings.md), the [updated English report](reports/optimization/Optimization_Report.html), and [controlled algorithm comparison](reports/optimization/controlled_algorithm_comparison.csv). The new comparison uses five methods under identical controls and reports **mean** wealth gaps, improvements over the initial rule-search winner, and measured runtime.

Use `scripts/fast_client_screen.py` for quick rule-seeded, cached screening, `scripts/compare_search_methods.py` for the five-method comparison, and `scripts/benchmark_search_acceleration.py` for both acceleration pilots. Reproduction commands and checksum-verified raw results are in [the report-folder README](reports/optimization/README.md). The existing model support restrictions still apply.

Redundant embedded source copies and an obsolete patch in the historical Household A report have been removed. Canonical source files, regression tests, historical results and the original frozen research bundle remain available. The former separate warm-start/cache pilot wrappers were consolidated into one maintained command.

## Optimization research (December 13, 2026)

This branch, `research/optimization`, extends the checkpoint 2 review. Start with the [optimization report and snapshot package](reports/optimization/README.md), [winner comparison](reports/optimization/winner_summary.csv), and [factor study](reports/optimization/factor_scenarios.csv). Source scripts and annual policy controls are saved at their normal paths; the complete frozen results and provenance are in a checksum-verified restore bundle.

The snapshot replays all 36 saved policies and passes 147 tests. Conversions lead in A/C/D and gifting in B for the base cases; asset-size changes cause pathway switches in B-H2/H3 within the tested range. These are best-found feasible schedules, not full-model global optima. LP certificates apply only to simplified surrogate models. The dedicated 576-run annealing campaign is complete. Snapshot metadata lists any continuing annual searches separately. Earlier checkpoint reports below are historical comparisons.

## Checkpoint 2 extension (December 8, 2026)

The twelve-case research extension uses `engine_extended.py` and `tax_extended.py`; the historical Household A engine remains separate. See [checkpoint 2 report](reports/checkpoint2/Checkpoint2_Report.html), [winner/runner-up table](reports/checkpoint2/winner_runner_up.csv), and [assumptions](docs/extension_assumptions.md). The report folder includes `restore_checkpoint2.py`: run `python3 reports/checkpoint2/restore_checkpoint2.py --destination . --overwrite` from the repository root to restore the 36 saved ledgers and complete review evidence. See the report-folder README before replacing differing files. Run `python scripts/run_twelve_cases.py` to regenerate them, then `python scripts/prepare_checkpoint2.py` and `python scripts/checkpoint2_sensitivity.py`. This snapshot passes 141 tests and 621 selected independent formula checks, not a complete tax audit. Older A-only coverage statements below describe the historical checkpoint.

## Local employer-baseline review (December 4, 2026)

The November 24 employer email selects RMD-only Hold as the primary baseline;
elective owner IRA distributions are a sensitivity, not the primary control.
Run `python scripts/review_household_a.py` to replay the saved controls, enforce
`simulate(..., hold_rmd_only=True)`, audit all twelve ledgers, and produce the
updated comparison and wealth-difference decomposition under
`results/employer_review/`. This is replay, not a new search. Household A's saved
RMD/spending-only controls already have zero excess owner IRA distributions,
so enforcing the stricter constraint leaves those results unchanged.

The default simulator remains backward compatible. Use `hold_rmd_only=True`
explicitly for the employer baseline; otherwise spending-driven IRA withdrawals
remain possible. The original checkpoint script and results below are historical
and still use the broader Hold definition. Tax law has not been independently
revalidated in this local review. Five regression tests cover the new constraint.

The authoritative requirements are [the employer V2 workbook](data/ProjectC_Scope_and_Sample_Data_v2.xlsx), replacing the old 90-variable roadmap. The active checkpoint compares Hold, Convert and Gift for **Household A against H1, H2 and H3**. No B/C/D implementation or analysis was undertaken in the Household A audit.

The model uses one funded annual accounting engine, deterministic 6% nominal returns, fixed death ages, identical owner spending, federal/MA/FL taxes and NY MFJ heir taxes, estate/gift accounting and the common ten-year inherited horizon. A separate replay independently reconstructs accounts, tax, RMDs and terminal values. All five employer checks pass for each heir profile. The full suite currently has **111 passing tests**.

## Run

Python 3.11+, from this directory:

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[test]'
.venv/bin/python -m pytest -q --junitxml=results/checkpoint1/tests.xml
.venv/bin/python scripts/checkpoint_v2.py
```

The default command performs two seeded schedule searches for each profile; it may take several minutes. Returns and death ages are never randomized. Recheck existing winning controls, validations, audits and exports without repeating the search:

```bash
.venv/bin/python scripts/checkpoint_v2.py --reuse-search
```

Saved search input checksums, seeds and budgets must match. Replaying saved controls is not a new optimization. An advisor can copy the original workbook, edit its Household A / heir-profile inputs without editing Python, then run:

```bash
.venv/bin/python scripts/checkpoint_v2.py --workbook data/advisor_inputs.xlsx --output results/advisor
```

Keep the original sheet labels and supported MA owner / FL Single or NY MFJ heir profiles. All original households remain loaded from the workbook; only A runs.

## Results and review

- [Checkpoint report: results, hypotheses, accounting audit, robustness and limitations](results/checkpoint1/report.md)
- [Excel output: comparisons, twelve ledgers, sensitivities, validations and assumptions](results/checkpoint1/checkpoint1.xlsx)
- [Independent audit methodology](docs/v2_household_a_audit.md)
- [Sources and applicable tax years](docs/v2_sources.md)
- [Dated assumptions and employer confirmations](docs/v2_assumptions.csv)
- [Scope comparison](docs/v2_gap_analysis.md)

The original A-H1 comparison reported a 9.38% conversion improvement against two prescribed withdrawal patterns. The audit found substantially better feasible holding policies. The current report presents **both** RMD/spending-only holding with optimized heir withdrawals and holding with elective taxable owner distributions retained in taxable investments. Employer confirmation of that Hold definition is flagged. No result is presented as a proven global optimum.

Important limits include projected future tax law, standard deductions rather than itemization, unspecified NY municipality, missing historical MAGI and IRA state basis, and an appreciation-only taxable portfolio assumption. Social Security taxation and NIIT remain excluded as directed by scope. No independent human tax-professional review has occurred. B/C/D and the full twelve-case analysis remain deferred.

## Historical V1

V1's solver, scripts and 78 regression tests remain available for their original scenarios. See [archived V1 README](docs/v1_readme.md). V2 reuses its federal bracket and RMD specifications, while the nonlinear household accounting and independent audit reside in separate modules. Historical coverage reports are not the active development roadmap.
