# Checkpoint 1 — audited Household A across H1, H2 and H3

Scope: Household A only. B/C/D have not been implemented or simulated in this work. Results are the best tested policies under disclosed assumptions, not proven global optima.

## Results

All values below are after modeled tax, at December 31, 2064, expressed in January 1, 2026 purchasing power (39 inflation periods).

| Case | Hold incl. elective distributions | Convert | Gift | Winner | Winning improvement vs stronger hold | Employer hypothesis |
|---|---:|---:|---:|---|---:|---|
| A-H1 | $6,335,065 | $6,462,152 | $6,204,325 | convert | $127,087 (2.01%) | Holding competitive; conversion gain small |
| A-H2 | $6,124,070 | $6,423,463 | $5,816,938 | convert | $299,393 (4.89%) | Conversion likely favored |
| A-H3 | $6,019,653 | $6,405,870 | $5,521,793 | convert | $386,217 (6.42%) | Conversion clearly favored |

The primary Hold column includes tested elective owner IRA distributions retained in taxable assets. The employer should confirm whether this is allowed within its Hold definition. To avoid relying on that interpretation, the required RMD/spending-only owner comparator is also shown below, with independently optimized heir withdrawals and separately audited ledgers.

| Case | Hold with RMD/spending only | Convert | Conversion margin vs this hold |
|---|---:|---:|---:|
| A-H1 | $5,831,954 | $6,462,152 | $630,198 (10.81%) |
| A-H2 | $5,524,068 | $6,423,463 | $899,395 (16.28%) |
| A-H3 | $5,205,459 | $6,405,870 | $1,200,411 (23.06%) |

For A-H1, the broader hold comparator changes the conversion margin from the originally reported 9.38% to 2.01%. The stronger hold result is consistent with the employer expecting holding to be competitive; conversions still win the tested comparison. H2/H3 conclusions must be read with the dollar and percentage margins above.


Each strategy's dollar and percentage improvement, profile income/state, hypothesis assessment and independent audit status are in comparison.csv and the Comparison worksheet.

## What the original 9.38% meant

The archived A-H1 report compared $5,821,508 holding with $6,367,721 conversion: a $546,214 (9.38%) improvement. That was a comparison against two prescribed heir patterns, not a global result. The original terminal-date tax decomposition showed conversion's extra owner tax offset by lower heir tax, lower survivor IRMAA and lower MA estate tax. The employer's hypothesis is qualitative; a low-income heir can still face higher brackets when substantial IRA distributions and taxable gains stack on baseline income. The surviving owner also files Single for 2050–2054.

One funding defect was corrected: when prior inherited distributions caused a later IRMAA surcharge and current cash distributions were insufficient, the old ledger reduced taxable basis dollar-for-dollar without realizing gains on the securities sold. The corrected engine solves the sale/tax circularity. Original policies are replayed in original_policy_replay.json; the original artifacts remain under prior_a_h1/. This correction does not materially change the three original chosen A-H1 policies (all within one cent); it matters for more aggressive withdrawal schedules. Optimization gains are reported separately.

## Broader schedule search

Search seeds: 4511,8923; differential-evolution generations: 24. Investment returns and mortality stay deterministic. Search spans all four required federal bracket targets, annual bracket choices, additional gift sizes, nine independently controlled heir withdrawal fractions, five owner-period conversion amounts, then free annual conversion amounts and two coordinate sweeps. Every retained candidate uses the same funded accounting engine. Holding gets both an heir withdrawal search and additional taxable IRA distributions retained in the owner taxable account. These distributions pay full owner tax and are neither conversions nor gifts; the RMD/spending-only hold remains in the original-policy comparison. Both original withdrawal patterns remain candidates. No global optimality is claimed; the search has no global upper bound and cliff-sensitive local optima may remain.

| Case / pathway | Original bracket/pattern search | Broader best | Additional wealth found |
|---|---:|---:|---:|
| A-H1 / hold | $5,821,508 | $6,335,065 | $513,558 |
| A-H1 / convert | $6,367,721 | $6,462,152 | $94,431 |
| A-H1 / gift | $6,189,845 | $6,204,325 | $14,480 |
| A-H2 / hold | $5,494,986 | $6,124,070 | $629,084 |
| A-H2 / convert | $6,323,574 | $6,423,463 | $99,889 |
| A-H2 / gift | $5,690,019 | $5,816,938 | $126,920 |
| A-H3 / hold | $5,152,721 | $6,019,653 | $866,932 |
| A-H3 / convert | $6,297,722 | $6,405,870 | $108,148 |
| A-H3 / gift | $5,516,165 | $5,521,793 | $5,628 |

Search diagnostics include evaluation counts, infeasible schedules, stage improvements and seed results. Exact winning annual controls are in run_inputs.json and the annual ledgers.

## Independent verification

A separate replay reconstructs all nine main winning ledgers and three RMD/spending-only hold controls from workbook opening balances and recorded decisions. It does not call production tax, RMD, funding, transition or terminal-wealth helpers. Federal tax is integrated through marginal-rate changes; MA estate tax uses published base-credit rows; NY recapture is rebuilt from explicit worksheets. IRS RMD tables were freshly extracted from the official publication and matched the existing tables. It checks account continuity, proportional cost-basis sales, tax funding, SS/spending, MFJ-to-Single switch, rollover, RBD minimums, terminal IRA/Roth liquidation, MA estate tax, portability and the 39-period deflator. The separate terminal tax-opportunity-cost identity also reconciles every winner to its zero-tax counterfactual. This is an independent implementation audit, not a tax-professional review.

| Ledger | Replay | Maximum discrepancy |
|---|---|---:|
| H1_hold_rmd_spending_only | PASS | $0.0000000075 |
| H1_hold | PASS | $0.0000000112 |
| H1_convert | PASS | $0.0000000007 |
| H1_gift | PASS | $0.0000000149 |
| H2_hold_rmd_spending_only | PASS | $0.0000000075 |
| H2_hold | PASS | $0.0000000075 |
| H2_convert | PASS | $0.0000000037 |
| H2_gift | PASS | $0.0000000112 |
| H3_hold_rmd_spending_only | PASS | $0.0000000037 |
| H3_hold | PASS | $0.0000000075 |
| H3_convert | PASS | $0.0000000037 |
| H3_gift | PASS | $0.0000000186 |

The five employer checks were rerun for all three profiles after the changes (validation_by_profile.json); the shared H1 summary is: 1 PASS, 2 PASS, 3 PASS, 4 PASS, 5 PASS. Numeric controls and residuals are in validation.json. The independent manual opening-year tax is $0 federal and $3,194.31 MA.

## Explanation by tax channel

Amounts below are taxes plus foregone 6% growth to the common terminal date, deflated to 2026 dollars. They are not current tax bills. Their sum explains the complete difference in terminal wealth.

| Case / pathway | Owner income tax effect | Heir income tax effect | IRMAA effect | Estate effect | Total effect |
|---|---:|---:|---:|---:|---:|
| A-H1 / hold | $1,338,081 | $539,325 | $0 | $458,466 | $2,335,872 |
| A-H1 / convert | $1,727,125 | $65,422 | $4,865 | $411,373 | $2,208,785 |
| A-H1 / gift | $1,301,670 | $1,089,624 | $19,257 | $56,062 | $2,466,612 |
| A-H2 / hold | $1,354,312 | $736,036 | $0 | $456,518 | $2,546,867 |
| A-H2 / convert | $1,732,724 | $99,139 | $4,865 | $410,746 | $2,247,474 |
| A-H2 / gift | $1,190,165 | $1,436,200 | $42,957 | $184,676 | $2,853,998 |
| A-H3 / hold | $1,302,871 | $881,441 | $4,865 | $462,108 | $2,651,284 |
| A-H3 / convert | $1,732,228 | $117,173 | $4,865 | $410,801 | $2,265,067 |
| A-H3 / gift | $1,583,948 | $1,548,158 | $17,038 | $0 | $3,149,144 |

H2/H3 add NY income tax on traditional IRA withdrawals and taxable gains; each heir's inherited-pension exclusion is limited to their half of the decedent's $20,000 amount, projected with workbook inflation. MFJ benefit recapture is included. Higher baseline heir income tends to raise the avoided traditional-IRA tax, but terminal capital-gain stacking and the optimized withdrawal pattern also matter. Gifting reduces the owner estate while paying owner tax sooner and leaving taxable gains in heirs' hands. Compare the measured channel effects above rather than assuming that any pathway must win.

## Assumptions that affect the comparison

The workbook supplies total returns, not dividend yield. Base taxable portfolios are appreciation-only and realize remaining gains at the terminal date. That defers tax but can bunch gains in year ten; Roth avoids that gain tax. This is an explicit assumption, not evidence that a real taxable portfolio earns 6% tax-free. Annual realization is tested below. Conversion tax is paid from tracked household assets, including realized gains and lost future growth; no external money appears. Spending is identical. First-death marital transfers and basis step-up, federal portability and fixed survivor spending are assumed. MA estate thresholds are projected with workbook inflation; a fixed nominal MA-law counterfactual is also reported. Roth has no annual inherited RMD but is fully distributed within ten years. Earlier Roth withdrawals are tested; their taxable reinvestment is taxed.

Sensitivity rows replay each main winning schedule under changed assumptions; they are **not reoptimized**, so they measure conditional effects rather than new optimum comparisons.

| Case | Assumption | Hold | Convert | Gift | Conversion margin |
|---|---|---:|---:|---:|---:|
| A-H1 | Base | $6,335,065 | $6,462,152 | $6,204,325 | $127,087 |
| A-H1 | No estate tax | $6,753,039 | $6,846,275 | $6,255,435 | $93,236 |
| A-H1 | No IRMAA | $6,335,065 | $6,466,498 | $6,222,589 | $131,433 |
| A-H1 | Fixed nominal MA exemptions/estate amounts | $6,072,330 | $6,207,836 | $6,064,817 | $135,506 |
| A-H1 | Annual taxable gain realization | $6,228,976 | $6,446,850 | $5,871,035 | $217,875 |
| A-H1 | IRA first for spending and taxes | $6,318,857 | $6,127,184 | $6,216,046 | $-191,673 |
| A-H1 | Starting taxable basis equals market value | $6,342,802 | $6,557,029 | $6,292,047 | $214,227 |
| A-H1 | No starting external taxable portfolio | $2,692,676 | $2,270,359 | infeasible | $-422,317 |
| A-H1 | Even inherited Roth distributions | $6,318,779 | $6,244,936 | $6,188,039 | $-73,843 |
| A-H2 | Base | $6,124,070 | $6,423,463 | $5,816,938 | $299,393 |
| A-H2 | No estate tax | $6,526,459 | $6,794,575 | $5,979,718 | $268,117 |
| A-H2 | No IRMAA | $6,124,070 | $6,427,835 | $5,857,147 | $303,765 |
| A-H2 | Fixed nominal MA exemptions/estate amounts | $5,870,606 | $6,177,339 | $5,641,509 | $306,733 |
| A-H2 | Annual taxable gain realization | $5,987,203 | $6,392,357 | $5,535,142 | $405,154 |
| A-H2 | IRA first for spending and taxes | $6,110,014 | $6,069,642 | $6,013,616 | $-40,372 |
| A-H2 | Starting taxable basis equals market value | $6,128,704 | $6,527,920 | $5,868,102 | $399,215 |
| A-H2 | No starting external taxable portfolio | $2,609,121 | $2,255,346 | infeasible | $-353,775 |
| A-H2 | Even inherited Roth distributions | $6,102,206 | $6,116,692 | $5,795,074 | $14,486 |
| A-H3 | Base | $6,019,653 | $6,405,870 | $5,521,793 | $386,217 |
| A-H3 | No estate tax | $6,303,547 | $6,767,962 | $5,521,793 | $464,415 |
| A-H3 | No IRMAA | $5,985,583 | $6,410,254 | $5,535,114 | $424,671 |
| A-H3 | Fixed nominal MA exemptions/estate amounts | $5,764,545 | $6,165,574 | $5,444,051 | $401,029 |
| A-H3 | Annual taxable gain realization | $5,864,578 | $6,382,720 | $5,033,760 | $518,142 |
| A-H3 | IRA first for spending and taxes | $5,943,466 | $6,005,739 | $5,498,343 | $62,272 |
| A-H3 | Starting taxable basis equals market value | $5,992,947 | $6,492,473 | $5,625,065 | $499,526 |
| A-H3 | No starting external taxable portfolio | $2,517,918 | $2,198,716 | infeasible | $-319,202 |
| A-H3 | Even inherited Roth distributions | $5,877,801 | $6,079,178 | $5,497,649 | $201,377 |

NY recapture can make fixed-schedule sensitivities discontinuous. Worksheet selection uses taxable income, while the recapture phase uses NYAGI. The independently checked published boundary can therefore create a large tax jump. The H3 comparison below traces the no-IRMAA sensitivity; it is not a reoptimized outcome. Near-boundary H3 magnitudes warrant tax-professional confirmation.

| H3 Hold sensitivity | Terminal NYAGI per heir, 2026 units | NY taxable income | Worksheet |
|---|---:|---:|---:|
| Base | $2,170,514 | $2,154,464 | 3 |
| No IRMAA | $2,171,593 | $2,155,543 | 4 |

## Presentation limits and remaining confirmations

- The nine main ledgers and three strict Hold controls pass independent reconstruction under the stated model conventions. They do not certify complete legal tax returns or prove global optimality.
- Social Security taxation and NIIT remain explicitly excluded by employer scope. Standard deductions are used; itemization/SALT optimization and detailed gain-loss lots are absent.
- NY calculations cover H2/H3 MFJ state residents outside NYC/Yonkers, without dependents or baseline pension income. Municipality, baseline deductions and eligibility should be confirmed; NYC/Yonkers taxes are not silently assumed to be New York State tax.
- Future law is a projection from 2026 rules, including NY rates; state fixed-dollar indexing and IRMAA projections need employer confirmation. Initial 2024/2025 MAGI remains assumed below IRMAA thresholds.
- One Medicare-eligible person per heir tax household is modeled because heir-spouse ages are unspecified. Owner spouses are each modeled. Benefits/spending are annual, year-end cash flows; deaths occur December 31. Alternative transaction patterns are searched within those conventions, not monthly timing.
- Assets pass outright to a US-citizen spouse; equal taxable ownership, no prior taxable gifts and fully pretax MA IRA basis are assumed. Other property grows with inflation and is liquidated at final death. Estate taxes must be funded by taxable assets/property; paid-gift-tax estates remain guarded. Those guards do not bind the reported A results.
- The terminal convention is January 1, 2026 purchasing power, using 39 inflation periods. An end-2026 price base would multiply all reported wealth and dollar improvements by 1.025, leaving percentages/rankings unchanged. Future IRMAA payable after 2064 is outside the specified horizon.
- No B/C/D implementation or analysis was undertaken. No independent human tax-professional review has occurred. Confirm the assumptions above before presenting these as advisor recommendations.

## Reproduce

```bash
.venv/bin/python -m pytest -q --junitxml=results/checkpoint1/tests.xml
.venv/bin/python scripts/checkpoint_v2.py
```

The Excel workbook contains comparison, nine main annual ledgers plus three strict Hold controls, sensitivities, tax effects, independent audit, employer checks, policy candidates and assumptions. Source URLs/tax years and audit details are in docs/v2_sources.md and docs/v2_household_a_audit.md.
