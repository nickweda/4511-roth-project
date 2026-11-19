> Historical V1 reference. The active requirements and priorities are in [V2 gap analysis](v2_gap_analysis.md).

# V1 formulation and timing

The workbook specifies 90 variables in ten modules: owner household (19), beneficiaries (10), federal income tax (10), state/local tax (5), Medicare (2), retirement rules (11), gift/estate tax (10), markets (7), policy decisions (8), and outputs (8). Priorities are 67 Core, 12 Phase 2, and 11 Optional. Only eight rows in module I describe policy decisions; other rows include states, inputs, constraints, and outputs. Row 71 also allows an asset-location decision. V1 does not optimize all spreadsheet rows.

The Read Me emphasizes spouse-first inheritance, annual inherited RMDs after RBD, estate exposure, heir-bracket segmentation, heuristic comparisons, and exact treatment of future cliffs. The requested V1 intentionally postpones much of that Core scope. Workbook row 83 calls tax PV a primary objective; the user's explicit instruction supersedes that: this implementation maximizes common-date heir after-tax wealth. Tax totals are descriptive, not the objective.

## Architecture

- `scripts/build_registry.py`: lossless extraction of every Variables cell, workbook SHA-256, and ID-level coverage.
- `config/`: household assumptions, separate federal tax parameters, separate IRS divisor tables.
- `src/rothopt/tax.py`: reusable progressive ordinary tax and incremental tax functions.
- `src/rothopt/model.py`: configuration guards, RMDs, independent simulation, cash budgets.
- `src/rothopt/optimize.py`: affine balance transitions and tax epigraphs, solved with SciPy HiGHS.
- `src/rothopt/benchmarks.py`: explicit conversion and inherited withdrawal heuristics.
- `scripts/run_example.py`: input snapshots, strategy comparisons, annual CSVs, graphs.
- `tests/`: published-table checks, conservation identities, enumerated small cases, feasibility and unsupported-scenario checks.

## Calendar and cash flows

Year `t` starts with prior December 31 balances `T[t-1]`, `R[t-1]`, and `C[t-1]`. Starting balances in the configuration are therefore balances on December 31 preceding `start_year`. Returns accrue first. All distributions, conversions, and taxes occur at year-end; new Roth conversions and cash distributions earn returns starting the following year. RMD amounts use prior year-end traditional balances, not post-growth balances.

Death occurs on December 31 of `death_year`, **after** the owner takes that year's RMD, makes conversions, and pays income tax. That full year's distributions and conversions are taxed to the owner. This is a deterministic convention, not a treatment of partial-year deaths. There is no unsatisfied death-year owner RMD transferred to the heir. The next calendar year is inherited year 1. The terminal date is December 31 of `death_year + 10`, after all traditional and Roth distributions. Owner cash passes to the heir at death without a modeled estate charge. No traditional IRA basis step-up is applied.

The owner is single, born in a supported cohort (1951–1958 or 1960 onward), starts strictly after the cohort RMD age, and has a qualified existing Roth. The sole adult heir is more than ten years younger and is assumed neither disabled nor chronically ill. Trusts and other EDBs are outside V1. Initial years before 2029 are rejected because the temporary senior deduction phaseout is deferred. The 2030 example uses a 1956-born owner age 74, with the first RMD year already past.

## Decisions and states

For each owner year, decisions are conversion `c[t] >= 0` and cash IRA distribution `d[t] >= 0`. For the ten heir years, decisions are inherited traditional distribution `w[k] >= 0`. Additional variables `z[t]` represent incremental ordinary tax. Traditional, Roth, and cash balances are affine expressions of decisions, not independent policy decisions.

Let `u[t]` be `d[t]` in owner years and `w[k]` in heir years, and let conversions be zero after death. For gross ordinary baseline income `b[t]` and progressive tax function `F[t]`:

```
z[t] = F[t](b[t] + u[t] + c[t]) - F[t](b[t])
T[t] = (1 + r_T[t]) T[t-1] - u[t] - c[t]
R[t] = (1 + r_R[t]) R[t-1] + c[t]
C[t] = (1 + r_C_net[t]) C[t-1] + u[t] - z[t]
```

Baseline income and its baseline income tax are outside the investment budget: all after-tax baseline income is assumed consumed. Incremental taxes on distributions and conversions are paid from the tracked cash account, funded by starting cash, net cash returns, and cash IRA distributions. Extra owner cash withdrawals are allowed and taxed; proceeds remaining after tax stay with the owner until inheritance. They are **not lifetime gifts**. The optimizer cannot borrow or withdraw Roth funds to fund taxes. A cash balance of zero is permitted; no spending or liquidity reserve is imposed.

The taxable account is cash-like with exogenous returns **net of all investment income tax and liquidation tax**. It has no separate unrealized gains, sale tax, or cost basis. This approximation is explicit; it is not a securities-account tax implementation. Tax drag is not added to the displayed ordinary tax totals.

At terminal date, qualified Roth assets are distributed entirely into cash tax-free, with no further growth that year. V1 fixes that Roth schedule. It does not optimize early inherited Roth distributions; deferring them is attractive in the example where Roth growth exceeds net taxable growth, but is not asserted optimal for every allowed return path.

## Constraints

- Every account balance and decision is nonnegative.
- `u[t] + c[t] <= (1 + r_T[t]) T[t-1]`.
- Owner `d[t] >= T[t-1] / Uniform(age[t])`. The RMD is a separate cash distribution before conversion; it cannot be converted.
- In inherited years 1–9, `w[k] >= T[t-1] / L[k]`, with `L[k] = max(1, max(Single(heir age in year 1), Single(owner age at death)-1) - (k-1))`.
- In inherited year 10, `T[terminal] = 0`, so all remaining post-growth assets must be paid out. No separate life-expectancy minimum is added in year ten; the full-liquidation equality is the final distribution requirement.
- Cash cannot go negative after payment of incremental taxes. Thus a conversion requires an actual funding source.

Returns of -100% or less are rejected (a small positive gross growth factor is required). Very severe losses can render statutory RMD constraints infeasible in this annual timing approximation; the solver/benchmarks report failure rather than relax RMD requirements.

## Objective, solver and checks

Maximize terminal `C + R` (R is transferred into C by the final simulator row). All initial cash, reinvested after-tax RMDs, inherited cash distributions, qualified Roth wealth, and deterministic growth are included on the same date. Outstanding traditional balances must be zero. No gift or estate tax is calculated: these pathways are deferred, so V1 applies only to scenarios assumed outside those exposures.

For monotone progressive marginal rates, `F(g) = max_j(a[j]*g + b[j])`, including a zero line for the standard deduction. Enforce `z[t] >= a[j]*(baseline + u[t] + c[t]) + b[j] - F(baseline)` for every segment. This is an exact epigraph, not a smoothed tax approximation. Increasing tax reduces terminal wealth since all growth factors are positive, so an optimum has tight actual taxes. Parameter guards reject nonmonotone rates, invalid brackets, and negative deductions. Future phaseouts or cliffs cannot be inserted into this convex LP without reformulation.

SciPy `linprog(method='highs')` solves the resulting continuous LP globally within numerical tolerances. Solver monetary units scale the largest initial balance to at most one million units; results are converted back to dollars. Every run checks solver success, inequality/equality and bound residuals (maximum $0.02), then independently simulates the decisions with freshly calculated taxes and confirms terminal wealth against the LP (maximum $0.05 difference). Primal/dual gap and complementary slackness must each be within $0.05; dimensionless stationarity and dual-sign errors must be below 1e-7; every annual tax epigraph must be tight within $0.02. Alternative `highs-ds` and `highs-ipm` methods and presolve settings are exposed for validation. A successful solve establishes the V1 optimum, not optimality under omitted taxes or household rules.

Validation includes published 2026 bracket tax amounts, flat-tax/no-growth wealth conservation, a one-owner-year case with a known 10% lower bound on tax plus a 21-by-21 enumeration over conversions and penultimate withdrawals, and comparison against feasible heuristics. Synthetic tax schedules in tests are mathematical fixtures, not legal parameters.

## Benchmarks

All use the same simulator and tax functions. Owner heuristics withdraw the annual RMD only and cap conversions by IRA availability and actual cash funding:

1. `no_conversion`: zero conversions.
2. `bracket_fill`: after baseline income and RMD, fill the current marginal bracket; exact thresholds enter the bracket above, and the top bracket has no finite cap.
3. `equal_conversion`: target initial traditional balance divided by number of owner years, a constant dollar target. Annual availability/funding caps may reduce it; therefore realized amounts need not be equal.

Their default inherited schedule takes annual RMDs in years 1–9 and all remaining post-growth assets in year 10. `no_conversion_level_heir` instead withdraws max(RMD, post-growth balance / remaining years). `no_conversion_optimized_heir` fixes the same owner's zero-conversion/RMD schedule and optimizes only the heir's withdrawals. These extra comparisons distinguish conversion benefits from better inherited withdrawal timing.

## Phase 2 roadmap

1. Spouse accounts and rollover election, two death dates, filing transitions, then non-EDB inheritance.
2. Social Security taxation, temporary deductions, IRMAA lookbacks/cliffs, state rules and exact nonlinear/mixed-integer formulation where needed.
3. Taxable securities basis and realized gains, death step-up for eligible assets only, estate exposure and §691(c).
4. Lifetime IRA-funded cash gifts, annual exclusions vs exemption use, gift tax and estate interactions; compare gift/convert/hold/hybrids with the same terminal objective.
5. Spending, withdrawal sequencing across all accounts, household archetypes and estate-exposure segmentation.
6. Mortality/stochastic returns only after deterministic validation.

The generated gap analysis covers all 90 original IDs, including partially implemented Core variables. No V1 result claims to satisfy all employer Core requirements.

## Audit evidence

See [the V1 audit](v1_audit.md) for defects corrected, exact test coverage and limitations. `src/rothopt/validation.py` independently slices tax brackets and reconstructs ledger accounting; `scripts/validate_v1.py` records scenario and solver certificates in `results/audit/`. HiGHS does not take an initial guess in this interface; algorithm/presolve comparisons test numerical consistency instead.
