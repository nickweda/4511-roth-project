> Historical V1 reference. The active requirements and priorities are in [V2 gap analysis](v2_gap_analysis.md).

# V1 validation and audit

Audit date: November 9, 2026. Scope: the existing deterministic V1 only. No V2 financial features were implemented.

## Conclusion

The corrected V1 maximizes the sole modeled heir's after-tax terminal wealth **within its stated restrictions**. The objective, tax funding, asset transfers, growth timing, RMDs in inherited years 1–9, and full liquidation in year ten reconcile numerically. The original 26 tests passed but did not expose several defects. Eight newly added regression cases initially failed; the defects were corrected. The final suite has **78 passed, 0 failed, 0 skipped**.

Additional evidence covers 15 scenarios and 75 independently reconciled ledgers. Six LP algorithm/presolve combinations agree on the example's optimal wealth within $0.000000001. These conclusions use ledger reconciliation, analytic reference solutions and primal/dual certificates; solver termination alone is not the acceptance criterion.

This is not full employer Core compliance or validation of a complete tax return. Before-RBD deaths, spouse-first inheritance, gifting, estate/state tax, Social Security, IRMAA, taxable securities basis, and spending remain outside V1. Before-RBD cases were tested for **explicit rejection**, not for correct economic outcomes.

## Scope and specification review

Reviewed all application modules (`model`, `tax`, `optimize`, `benchmarks`, package exports), all three original scripts, configuration files, packaging/dependency specifications, the original tests, README and modeling/source documents. Read the Excel workbook's Read Me, Summary and Variables sheets and compared the registry to the entire Variables sheet. Verified workbook SHA-256 and all ten module counts against Summary. The original IDs, all twelve columns, and all 90 variable records match the registry.

The workbook contains 67 Core, 12 Phase 2 and 11 Optional variables. The narrower requested V1 deliberately implements only part of that scope:

| Priority | Implemented | Partial | Deferred | Unsupported |
|---|---:|---:|---:|---:|
| Core | 11 | 26 | 30 | 0 |
| Phase 2 | 1 | 0 | 11 | 0 |
| Optional | 0 | 2 | 3 | 6 |
| Total | 12 | 28 | 44 | 6 |

“Implemented” refers to a workbook feature row under the V1 scenario restrictions. Partial coverage is not completion. See [all 90 ID-level assessments](gap_analysis.csv). The workbook describes tax PV as a primary research metric, but the user's explicit objective takes precedence: the optimizer maximizes terminal wealth, not minimum nominal tax or tax PV.

### Implemented V1 features

- One single owner and one single adult non-EDB heir receiving all modeled assets.
- Fully pretax traditional IRA, qualified existing Roth, and cash-like taxable balance.
- Deterministic owner death year, scalar or annual ordinary income paths, and account-specific annual returns.
- External 2026 federal ordinary tax brackets, standard/aged deductions, configurable assumed indexing.
- Joint optimization of owner conversions, owner cash IRA withdrawals, and all ten inherited traditional withdrawals.
- Explicit cash-funded incremental tax, nonnegative balances, owner RMDs, inherited annual RMDs, and year-ten liquidation.
- Qualified inherited Roth held through year ten and distributed tax-free at that date.
- Common simulation and terminal objective across benchmarks, annual schedules, comparative outputs and income sensitivities.

## Objective and accounting proof

Let `T`, `R`, and `C` be opening traditional, Roth and taxable cash balances. Each year first earns the configured account return. Let `c` be owner conversion, `u` owner cash IRA distribution or heir traditional withdrawal, and `z` incremental ordinary income tax:

```
z = F(baseline income + c + u) - F(baseline income)
T_next = (1+r_T)*T - c - u
R_next = (1+r_R)*R + c
C_next = (1+r_C_net)*C + u - z
```

Thus internal conversions and cash distributions cancel in aggregate:

```
T_next + R_next + C_next
  = (1+r_T)*T + (1+r_R)*R + (1+r_C_net)*C - z
```

This conservation identity is checked independently for every audited year. The conversion dollar leaves traditional exactly once and enters Roth exactly once. Cash distributions leave traditional exactly once and enter cash before their incremental tax is deducted. Existing taxable cash is included as an initial asset and diminished when it pays tax. Owner after-tax RMD surplus remains in cash and is inherited; it is neither omitted nor classified as a lifetime gift.

At year-ten end, traditional must be zero, qualified Roth is transferred into cash once, and the simulator reports `R=0`. Objective wealth is `C_terminal + R_terminal`; the LP includes Roth before that final internal transfer and the simulator includes it afterward. Those equivalent expressions reconcile. The public wealth helper now rejects unliquidated traditional balances, nonfinite assets, negative balances outside tolerance, and incomplete calendars, including CSV ledgers whose DataFrame metadata was lost.

The common date for every strategy in a scenario is **December 31 of death year + 10**. A change to death year also changes that scenario's terminal year; wealth from different death-year scenarios is not automatically a common-calendar-date comparison. The audit's later-death case tests feasibility/accounting, not economic ranking across different dates.

Baseline ordinary income and its own tax are outside the asset budget: all after-tax baseline income is assumed consumed. `z` is the tax increase caused by modeled IRA flows. This is correct for that assumption; it does not model salary savings or owner spending sufficiency. Taxable investment returns are specified net of investment and liquidation taxes. Those embedded taxes are absent from displayed ordinary-tax totals. Owner tax totals combine conversions and cash distributions; they are not exclusively conversion tax.

## Financial rules and timing

Checked the 2026 bracket and deduction parameters against [IRS Rev. Proc. 2025-32, sections 4.01 and 4.14](https://www.irs.gov/irb/2025-45_IRB). An independent bracket-slicing implementation matches the production maximum-of-affine-lines calculation at random incomes, every threshold and nearby cent amounts, ages below/above 65, both stored filing tables, and indexed future years. Household optimization still supports single filing only.

RMDs use prior December 31 balances. Owner cash RMDs are distinct from conversions; the model never converts the RMD. Inherited years 1–9 use the applicable initial Single Life factor, reduced annually; year ten empties the post-growth account. All 121 Single Life and 49 Uniform values match an independently extracted [IRS Publication 590-B Appendix B reference](https://www.irs.gov/publications/p590b), stored in `tests/fixtures/rmd_reference_2025.json`. The source also supports the annual-distribution and terminal-deadline framework. These checks concern the supported non-EDB case, not all beneficiaries.

All annual flows occur after growth. Death is December 31 after owner RMD, conversion and taxes; there is no unpaid owner death-year RMD. The heir's first year is the following calendar year. New contributions to Roth/cash earn returns starting the next year. Roth liquidates at year ten with no further taxable-account growth that year.

The owner starts strictly after the cohort RMD age; first-RMD deferral is excluded. Current source cohort treatment is documented in [IRS 2024-33](https://www.irs.gov/irb/2024-33_IRB). The 1959 parameter remains marked unverified and is rejected by default. Scenarios begin in 2029 or later and require an already qualified Roth. Frozen 2026 thresholds and optional future indexing are assumptions, not published future tax tables. No traditional IRA step-up is applied.

## Defects discovered and corrected

| ID | Finding | Correction and evidence |
|---|---|---|
| F1 | **Incorrect false infeasibility in inherited year ten.** The LP imposed both full liquidation and a prior-balance/life-expectancy minimum. After a 99% final-year traditional loss, the extra minimum could exceed the entire account, although the same fixed schedule passed the simulator. | Apply the life-expectancy constraint only before the final year; keep nonnegativity and the terminal equality. Regression fixes every decision to the same feasible benchmark schedule and confirms identical wealth. Years 1–9 constraints remain intact. |
| F2 | **Large-dollar numerical failures.** Dollar-scaled LPs failed on some $10B flat-tax and $1T ordinary-tax cases despite analytical feasibility. | Normalize solver monetary units, tighten solver tolerances, and convert decisions/objectives back to dollars. Analytic tests pass through $1T; all checks still use absolute dollar tolerances. This is numerical validation, not estate-tax validation. |
| F3 | **Unsafe terminal reporting helper.** It silently ignored residual traditional assets and pandas could skip a NaN cash value. It could also value a prematurely truncated ledger. | Reject nonfinite assets, material traditional residue, invalid balances and incomplete terminal calendars. Regressions include CSV metadata loss. Valid V1 example wealth is unchanged. |
| F4 | **RMD input validation gap.** Zero/negative beneficiary divisors could be masked by the longer-life maximum; an infinite owner divisor eliminated its RMD. | Validate all used raw divisors as finite and at least one before use, with a clear error for missing entries. Four deliberately corrupted-table cases now reject. Default IRS tables were correct. |
| F5 | **Incomplete post-solve evidence.** Old residual reporting omitted variable bounds, and no dual certificate or per-year tax-epigraph tightness was checked. | Check fixed/nonnegative bounds, primal/dual objective gap, stationarity, multiplier signs, complementary slackness and every annual tax slack, plus full simulation replay. Fail the run on tolerance violations. |
| F6 | **Additional input/numerical hardening.** Fractional calendar years and overflowed projections had no explicit guards; nonfinite account arithmetic needed an explicit check. | Validate integer year inputs, projected tax coefficients, solver coefficients/results, annual account/tax arithmetic and feasibility tolerance. Reject rather than report a nonfinite result. |

F1–F4 were reproduced by failing regressions against the pre-audit implementation. F5–F6 add explicit safeguards and evidence; they are not claims that the original example's accounting was wrong. No error was found in the configured federal thresholds, progressive-tax arithmetic, or valid default-example wealth.

## Optimization validation

This remains a deterministic **continuous linear program**. For increasing marginal rates, tax is the maximum of affine lines. Each tax epigraph variable has a strictly positive terminal cost under positive growth factors, so its optimum equals actual incremental tax. Annual tax tightness is now explicitly checked rather than inferred only from the final objective.

There is no initial guess in the supported HiGHS interface, so testing several `x0` values would not be meaningful. Instead, tested `highs`, dual simplex (`highs-ds`) and interior point (`highs-ipm`), each with presolve enabled and disabled. All six runs passed independent accounting and primal/dual checks. Exact schedules may differ when optima are degenerate; terminal objective and feasibility, not schedule identity, are the criteria.

Independent references:

1. Flat-tax/no-growth identity: `wealth = initial_cash + initial_Roth + (1-flat_rate)*initial_traditional`, tested from zero through $1T.
2. Progressive synthetic small case: every incremental dollar costs at least 10%; a feasible smoothed schedule attains the resulting analytical upper bound. The existing 21×21 restricted grid is retained. It enumerates conversion and penultimate withdrawal choices with earlier withdrawals fixed to RMDs; it is **not** exhaustive over the full continuous policy space.
3. Added complete finite grid: 3 owner cash-distribution choices × 3 conversion choices × 2^9 inherited withdrawal choices, followed by compulsory year-ten liquidation: **4,608 schedules**. Scalar reference arithmetic and the analytical flat-tax result agree with the LP. A finite grid alone is not a proof of continuous global optimality; the analytical and dual certificates provide that evidence here.
4. Independent full-ledger reconstruction uses bracket slicing and direct RMD-table access, without calling production tax, RMD, simulation, or terminal-wealth helpers. It also enforces conservation of total assets across internal transfers.

Acceptance thresholds are $0.02 for primal/funding/balance/tax-tightness checks, $0.05 for LP/simulator objective discrepancy, dual gap and complementary slackness, and 1e-7 for dimensionless stationarity and multiplier-sign checks. Output residuals are retained rather than silently rounded away. Arbitrarily large balances, growth rates or horizons are not guaranteed numerically stable; nonfinite/failed certificates reject the run.

## Benchmarks

Confirmed that every heuristic calls the same production simulator and tax functions, uses the same account returns and funding budget, and ends on the same date. For six owner/heir income combinations, each of the three conversion policies and both inherited schedules was also fixed into the LP; terminal values matched the simulator. The independent ledger reference verified all taxes, balances and constraints.

Heuristic owner withdrawals are RMD-only; their conversions are capped by available traditional funds and real cash for tax. The joint optimizer additionally chooses voluntary owner cash withdrawals. Consequently the optimized-versus-heuristic margin can include both conversion timing and withdrawal-policy improvements. The output's fixed-owner/no-conversion optimized-heir comparator helps isolate inherited withdrawal timing.

“Equal conversion” means a constant target equal to initial traditional divided by owner years, capped annually for assets/funding. Realized amounts need not be equal, and remaining traditional growth is inherited. “Bracket fill” uses the bracket after baseline income plus RMD; at a boundary the implementation selects the bracket immediately above. These are documented heuristic conventions, not universally optimal financial rules.

## Test and stress results

| Run | Result |
|---|---|
| Original unchanged suite | 26 passed, 0 failed |
| First new regression batch before fixes | 11 passed, 8 failed |
| Final complete suite | **78 passed, 0 failed, 0 skipped** |
| Independent scenario matrix | **15 scenarios, 75 ledgers passed** |
| Solver algorithm/presolve comparisons | **6 passed** |
| IRS divisor comparison | **170 of 170 entries match** |

The final JUnit record is [tests.xml](../results/audit/tests.xml). Numeric evidence is in [validation_summary.json](../results/audit/validation_summary.json), [scenario_checks.csv](../results/audit/scenario_checks.csv), [solver_checks.json](../results/audit/solver_checks.json), and [solver_variants.json](../results/audit/solver_variants.json). A hash/version [manifest](../results/audit/manifest.json) identifies audited input/source files and dependencies.

Across the 75 ledgers:

- Maximum independently reconstructed account-column error: $4.66e-10.
- Maximum independent ordinary-tax difference: $4.66e-10.
- Maximum conservation residual: $0.0002442.
- Maximum feasibility residual: $0.0006077.
- Example terminal-wealth spread over solver variants: $9.32e-10.

The larger residuals occur in the $1T stress scenario and remain below the absolute two-cent budget. Stress coverage includes zero traditional balance, all accounts zero, zero returns, lower/similar/higher heir income, high owner/low heir income, high inherited balances, no initial tax cash, a one-year conversion window, later death, nonconstant returns/income, bracket indexing and severe final-year loss. Separate tests exercise complete large conversion, fixed zero conversion, every inherited year 1–9 minimum, incomplete year-ten liquidation and infeasible funding. Before-RBD scenarios are consistently rejected by simulation, optimization and benchmarks.

Reran both example scripts. The default optimized end-2044 wealth remains **$3,054,393.60** versus **$2,766,493.46** for zero conversions/RMDs then final payout. The optimized schedule converts about $1.387M, pays $437,383 of incremental owner ordinary tax and $51,083 of incremental heir ordinary tax. Reproduced lower/similar/higher-income outputs remain consistent. These scenario outputs do not include omitted taxes or owner spending needs.

## Missing Core requirements and remaining limitations

Of 67 Core workbook rows, **56 are not fully implemented**: 26 partial and 30 deferred. The full list is in `gap_analysis.csv`; major outstanding groups are:

- Spouse ages/accounts, mortality sequence, filing transitions, rollover election and beneficiary classifications: IDs 1–3, 5, 20, 23, 25, 52.
- Taxable securities basis, other estate assets, retirement/income/spending structure: IDs 7–8, 10–15; some ordinary income can enter only as an aggregate path.
- State residence/income/exclusions/estate rules: IDs 19, 24, 40–41, 43.
- Capital gains, NIIT, Social Security, Medicare and future tax regimes: IDs 30, 33–35, 38, 45.
- RMD onset/before-RBD cases and unrestricted terminal horizon: IDs 29, 47, 51.
- Gift/estate exclusion, rates, gift splitting, prior gifts, §691(c), eligible asset step-up and tax-exclusive/inclusive interactions: IDs 58–62, 64–66.
- Broader economic assumptions, full tax drag and tax PV: IDs 28, 68, 70, 72, 74, 83.
- Survivor conversions, gifting, tax-payment source modeling with asset sales, spending sequencing, complete hybrids and policy caps: IDs 75–76, 78–79, 81–82.
- Complete estate-aware wealth, spending sufficiency, segmented ranking, break-even analysis and estate/IRMAA outputs: IDs 84–89.

No estate-exposure test is implemented. Very large cases validate numerical accounting under omitted estate taxes and should not be interpreted as real estate-planning recommendations. Taxes cannot be funded by selling appreciated securities or Roth withdrawals. No liquidity reserve or spending constraint protects the owner, and the example exhausts taxable cash at death. There are no mortality/market uncertainties or robustness objectives. Roth withdrawal timing is fixed; where net taxable growth exceeds Roth growth, this restricted optimum need not maximize wealth over a broader set of Roth schedules.

First-RMD deferral, partial-year death, unqualified Roth, IRA after-tax basis and more general beneficiary rules remain excluded. Severe losses in owner years or inherited years 1–9 can make the annual end-of-year timing model infeasible when the prior-balance RMD exceeds available funds; the model does not invent an exception or silently waive an RMD. This limitation needs a reviewed treatment before using such paths. Temporary senior deductions are avoided by the start-year restriction. Other federal tax-return provisions, including credits, AMT and NIIT, are absent; passing ordinary-tax tests is not complete federal-tax accuracy.

## Recommended changes before V2

1. Retain this audited V1 as a reference and run the regression suite, independent scenario matrix and source-manifest capture with every future tax/account change.
2. Agree on V2's supported household/tax scope and explicit non-EDB classification before adding features; resolve the 1959 cohort's verified status and first-RMD/death timing rules.
3. Obtain employer archetypes with account basis, spending and liquidity reserves, state residence, spouse/heir details and estate exposure. Avoid presenting the current unconstrained conversion schedule as an actionable recommendation.
4. Define an end-to-end cash/basis ledger and tax-payment attribution before introducing gifts, taxable asset sales, estate charges or §691(c). Preserve the conservation identity and common terminal date.
5. Select a formulation that can represent new nonconvex features exactly. The present convex-tax LP cannot simply absorb IRMAA cliffs, deduction/credit phaseouts, spouse elections or discrete policies as affine tax segments.
6. Extend independent legal/numerical references alongside each new feature. Compare future implementations to the V1 optimum whenever added features are disabled.

No V2 features were added in this audit. Financial scope and coverage classifications remain unchanged.
