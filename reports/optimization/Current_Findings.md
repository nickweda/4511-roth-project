# Roth project: current model, optimization and findings

Publication update: December 13, 2026. This adds controlled algorithm and acceleration studies to the frozen 14:28 long-search snapshot. It does not claim a newly reoptimized long-run result or replace that wealth reference.

## Accomplishment 1: a funded two-generation base model

We built a model to compare Hold, Roth conversions, and lifetime gifts funded by IRA distributions. The objective is heirs' final after-tax wealth divided by (1.025)^N, with N ending at the last parent's death plus the heirs' ten-year withdrawal window. Every pathway must fund the same spending, all modeled taxes, RMDs, and nonnegative balances. Inherited IRAs and Roths clear by year ten. Strict Hold forbids elective parent IRA withdrawals.

The deterministic assumptions are 6% nominal returns, 2.5% inflation, fixed death ages, two equal adult heirs and a baseline 30-year age gap. The engine tracks each spouse's IRA, Roth, taxable assets and cost basis, other property, prior gifts, portability, MAGI history, spouse transfers, basis step-up, estate taxes, inherited withdrawals and incremental heir taxes. Brent root finding settles tax-funding cash-flow circularities. Owl informed the planning discussion; the implementation is a custom Python cash-flow simulator with SciPy search, not a call to Owl's MILP solver.

The initial search compared 46 prescribed schedules per case plus one annual conversion-bracket sweep. Its limited rule menu motivated broader search.

## Accomplishment 2: broader decisions and faster screening

Owner conversion/gift fractions and heir IRA/Roth withdrawal fractions can vary by year. Search first used at most six owner-year blocks and then released individual years. Coordinate search perturbs one control and shrinks steps. Differential evolution combines differences across candidate schedules. Sobol spreads samples through the domain and near an incumbent. Pure dual annealing uses temperature-dependent jumps with embedded local refinement disabled. Powell performs derivative-free direction searches.

### Controlled five-method comparison

Identical archived starting policies, policy decoder, decision bounds, simulator and maximum 2,048 candidate evaluations per pathway. All 12 workbook cases, three pathways, one seed (4515), 180 runs. Method order rotates across cases. Powell may stop before the cap. Every retained final policy passed full replay within $0.01.

| Method | Mean sec/client | Mean wealth gap | Cases improved | Path matches |
|---|---:|---:|---:|---:|
| Coordinate search | 9.76 | 0.69% | 12/12 | 12/12 |
| Differential evolution | 9.51 | 1.18% | 3/12 | 12/12 |
| Sobol | 8.93 | 1.20% | 0/12 | 12/12 |
| Dual annealing | 8.68 | 1.20% | 0/12 | 12/12 |
| Powell | 4.28 | 1.16% | 3/12 | 12/12 |

Time includes all three pathways per client. Mean wealth gap is the arithmetic mean of percentage shortfalls to the frozen best-known research winner across the 12 clients. Cases improved counts clients with a greater best-of-three wealth than the initial rule-search winner. Path matches refers only to the leading pathway. These are different measures. Coordinate search improves all 12 client results. Powell stops sooner but improves only three client results. Shorter runtime does not establish equal solution quality.

Median gaps previously hid differences: DE, Sobol, annealing and Powell all had a 1.085% median because the same two middle cases were unchanged. Mean gaps and client improvement counts reveal their differences. This is a one-seed supplied-case experiment, not a universal ranking of optimizers.

### Final wealth from the long-search reference

The prior combined research search raises the best pathway's final wealth by 1.60–1.82% for A, 0.18–0.36% for B, 0.01–0.60% for C and 2.59–2.62% for D relative to the initial rule-search winner. A/C/D favor conversion; B favors gifting for all three heir profiles. These results combine methods and subsequent annual refinement; the short controlled comparison above is a separate experiment. See winner_summary.csv for all 12 dollar values.

### Acceleration pilots

Rule-grid initialization followed by annual coordinate search used 128 candidate evaluations per pathway, including initialization. Across 12 cases × 3 seeds, warm starts beat random initialization in all 36 client comparisons, with a median 4.10% wealth advantage. They match the long-search leading pathway in 36/36 cases, with a 1.06% median wealth gap and 0.67 seconds median screening time per client. Random initialization has a 5.37% median gap and 0.54 seconds median runtime. Warm starts improve short-budget quality, not per-evaluation speed.

A separate exact-policy cache pilot uses 36 paired runs and 512 objective evaluations per pathway. Model calls fall from 18,432 to 12,713 (31.03%), measured total runtime falls from 26.78 to 19.57 seconds (1.37×), and retained wealth is identical in every pair. The cache is scoped to a fixed household/heirs/tax setting and includes infeasibility results. Timings are local measurements. These pilots do not establish an arbitrary-client service guarantee.

The prototype screens all three pathways quickly, retains feasible policies and fully replays them. A practical next step is adaptive extra budget when leading pathways are close. That adaptive allocator is a proposed next step, not a completed or certified optimizer.

### Annual action timing

All best-found schedules start action in 2026. Milestones below use cumulative conversion/gift amounts in 2026 dollars, not terminal wealth. Ranges span H1–H3.

| Family | Pathway | 50% of lifetime action completed | 90% completed | Timing interpretation |
|---|---|---|---|---|
| A | Convert | 2039 | 2047–2048 | Spread across years |
| B | Gift | 2029–2030 | 2036–2039 | Larger early gifts |
| C | Convert | 2033–2035 | 2040 | Continue during RMD years |
| D | Convert | 2034 | 2041 | Largest conversion in 2026 |

Complete per-profile totals, action windows, peak years and RMD timing are in results/optimization_update/schedules.csv. These are case-specific best-found schedules, not universal dates or a proof of unique optimal timing.

## Accomplishment 3: explainable pathway switching

Controlled experiments identify mechanisms rather than only listing winners:

- Estate size: B-H2/H3 favor Convert at 80% of opening assets and Gift at 85%. The tested bracket is $30.64m–$32.555m, not an exact universal threshold.
- Account mix: at fixed nominal assets, increasing IRA/(IRA + taxable) from 30% to 60% changes B-H2/H3 from Gift to Convert. IRA-heavy assets can raise heirs' withdrawal tax exposure. Equal nominal wealth is not equal after-tax wealth.
- Estate taxes: removing federal and state death taxes removes Gift's lead in all three B profiles, helping explain its baseline advantage.
- Heir location changes can shrink conversion's margin without changing the winner. Higher spending can make strict RMD-only Hold infeasible without implying retirement itself is infeasible.
- In the original grid, income at 0.5–1.5× and age gaps 20–40 show no observed pathway switches. Tested boundaries depend on scenario search depth.

## Validation and scope

The original snapshot includes 147 passing automated tests and 36 full annual-policy ledgers. Sensitivity analysis adds 144 nonbaseline scenarios varying assets, income and age gap. Mechanism analysis includes 119 scenarios and 357 pathway results. The new controlled study adds 180 retained-policy replays. The quick-screen prototype reproduces all 36 pathway values for warm-start seed 110 exactly. The cache pilot verifies zero retained-wealth difference in 36 pairs.

Global optimality and applicability to real client cases remain to be validated for the full model. The simplified LP certificates do not certify this simulator. The existing supported state/family, paid-gift-tax estate and estate-liquidity restrictions still apply. Client JSON input does not broaden those rules. Tax law and assumptions are the existing project conventions, not a new independent tax audit.

## Reproduction and cleanup

Use the report-folder README for runnable commands, raw-result restoration and archived snapshot links. The two earlier one-off initialization/cache wrappers have been consolidated into scripts/benchmark_search_acceleration.py. Redundant source copies and an obsolete patch under reports/household_a_review/code_changes were removed. Canonical code and regression tests remain at their normal paths; previous commits preserve historical copies. No other branch or main is changed.
