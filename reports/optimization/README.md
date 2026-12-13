# Optimization research — presentation snapshot

Branch: `research/optimization`, based on `review/household-a-rmd-only` at `47a5e1fdfc36ab3f320cd889a9d4ee5e1747a095`.

Start with [English report](Optimization_Report.html), [winner summary](winner_summary.csv), [factor scenarios](factor_scenarios.csv), and [verification](verification.json). Snapshot time and in-progress statuses are explicit in verification.json. This snapshot is frozen. Stage statuses in verification.json distinguish the completed annealing campaign from any continuing annual search.

## Reproduce

The browser upload permission is unavailable, so binary data are preserved in checksum-verified text chunks. Keep every `optimization_bundle.part*.b64` beside `restore_optimization.py`. Source code is also saved at the normal repository paths. To restore the complete snapshot into a separate folder (default):

```sh
python3 reports/optimization/restore_optimization.py
```

To restore saved results into this checkout (replaces differing bundle files only):

```sh
python3 reports/optimization/restore_optimization.py --destination . --overwrite
python3 -m venv .venv
.venv/bin/pip install -e '.[test]'
.venv/bin/python -m pytest -q
ROTH_RESEARCH_OUTPUT=results/optimization .venv/bin/python scripts/overnight_research.py --rounds 16 --budget 2048
ROTH_RESEARCH_OUTPUT=results/optimization .venv/bin/python scripts/additional_optimization.py
ROTH_RESEARCH_OUTPUT=results/optimization .venv/bin/python scripts/annealing_campaign.py --budget 4096 --seeds 4
```

`overnight_research.py` resumes by experiment key. The additional script was configured with a historical presentation deadline; inspect/update its `DEADLINE` before rerunning later. Pure annealing and annealing-plus-Powell are separate configurations. Historical run logs contain no simulated random market returns: randomness affects candidate schedules only. These experiments can require hours; replay saved policies before repeating the full search.

## Interpretation

- 36 incumbent policies replayed with accounting and terminal checks; 147 automated tests passed before export.
- Asset scale caused four observed pathway switches across 48 noncentral scenarios; income scale and age gap caused none in their tested ranges. Failed feasibility is not counted as a switch.
- Factor scenarios are a shallower first-round experiment, not a final globally optimized sensitivity frontier.
- 12 LP certificates apply only to a simplified surrogate, not the full tax simulator. Stage and algorithm budgets differ; benchmark CSVs expose actual evaluations.
- No new tax-professional audit. Original tax assumptions, unsupported paid-gift-tax estates and funding restrictions remain relevant.
- No James email is prepared or sent for this phase.

## Files in the bundle

`results/optimization_snapshot/`: 36 ledgers, best policies, full algorithm runs, factor details, frozen stage checkpoints. `results/twelve_case_baseline/`: original comparison and controls. `scripts/`: optimization, follow-up, annealing campaign and export scripts. `src/rothopt/engine_extended.py`: annual fractional controls and opt-in age-gap sensitivity. `tests/test_optimization_research.py`: budget, reproducibility, guards and LP certificate tests.
