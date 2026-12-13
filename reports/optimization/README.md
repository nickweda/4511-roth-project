# Optimization research: current findings and reproducible snapshots

Branch: `research/optimization`. Start with [current findings](Current_Findings.md), [updated English HTML report](Optimization_Report.html), and [controlled comparison](controlled_algorithm_comparison.csv). The long-search winner table is still [winner_summary.csv](winner_summary.csv): the new short-budget experiments do not replace that frozen reference.

## What is new

- Five-method, same-controls comparison: coordinate, differential evolution, Sobol, pure dual annealing and Powell. Reports mean wealth gap, improvement over the initial rule-search winner, and runtime. One seed, 12 cases, 3 pathways, 180 retained-policy replays.
- Rule-based initialization pilot: 216 runs. Warm starts select the reference pathway in 36/36 case-seed comparisons, with a 1.06% median wealth gap.
- Exact candidate cache: 31.03% fewer model calls, 1.37× measured speedup, identical retained wealth in 36 pairs.
- Annual timing: conversion/gift milestones for every household and heir profile.
- Sensitivity evidence: 144 nonbaseline factor scenarios, plus [119 mechanism scenarios and 357 pathway results](mechanisms/Mechanism_Report.html).
- Redundant embedded Household A source copies/patch removed. Canonical source and historical model tests remain. Two local one-off pilot wrappers consolidated into `benchmark_search_acceleration.py`.

## Restore new raw results

Keep `research_update.bundle.b64` beside `restore_research_update.py`. Default extraction goes into a separate folder and verifies the archive and every file:

```sh
python3 reports/optimization/restore_research_update.py
```

To restore the new raw results and the archived baseline inputs into this checkout, explicitly allow replacement of differing files:

```sh
python3 reports/optimization/restore_research_update.py --destination . --overwrite
python3 -m venv .venv
.venv/bin/pip install -e '.[test]'
.venv/bin/python -m pytest -q
.venv/bin/python scripts/fast_client_screen.py --all --budget 128 --output results/advisor_screen.json
.venv/bin/python scripts/compare_search_methods.py --budget 2048 --output results/search_comparison_rerun
.venv/bin/python scripts/benchmark_search_acceleration.py --experiment both --output results/speed_pilot_rerun
.venv/bin/python scripts/build_research_update.py
```

`--case A-H1 --budget 64` provides a small smoke run for the comparison or pilot command. `fast_client_screen.py --input customer.json` accepts the existing Household/Heirs dataclass fields; this does not broaden supported states, family structures or estate-liquidity/tax rules. The annual engine remains deterministic. Adaptive budget allocation is a proposed next step, not implemented here.

`results/optimization_update/` contains frozen raw runs, summaries, per-case differences, timing data, final screening policies, tests.xml and verification.json. `research_update_manifest.json` records file hashes. Re-running benchmarks changes machine timings; it should not silently overwrite the frozen slide evidence. The generator reads the frozen update directory.

## Preserve and replay the earlier research snapshot

The [14:28 long-search report](Optimization_Report_2026-12-13_1428.html) is preserved. Keep every original `optimization_bundle.part*.b64` beside `restore_optimization.py` to restore the original 36 policy ledgers and historical optimization checkpoints:

```sh
python3 reports/optimization/restore_optimization.py
```

The original dedicated annealing campaign completed 576 runs. Historical `additional_optimization.py` / `annealing_campaign.py` orchestration uses a presentation deadline; inspect it before resuming later. The new pilot command bypasses that historical cutoff. Old benchmark stage budgets and starting policies differ, so do not pool them into the new controlled table.

Global optimality and applicability to real client cases remain to be validated for the full model. The original simplified LP certificates do not certify the full tax simulator. All measured timings are local supplied-case experiments.
