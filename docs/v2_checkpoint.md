# Current Checkpoint 1: Household A / H1, H2 and H3

This document supersedes the initial A-H1-only checkpoint description. [The generated report](../results/checkpoint1/report.md) is the current results deliverable. [The independent audit](v2_household_a_audit.md) explains the accounting, legal-source verification, cash-flow timing, corrected funding defect and expanded optimization. [The assumptions log](v2_assumptions.csv) identifies impacts and employer confirmations. No B/C/D implementation or analysis was undertaken.

## Commands and outputs

```bash
.venv/bin/python -m pytest -q --junitxml=results/checkpoint1/tests.xml
.venv/bin/python scripts/checkpoint_v2.py
```

The command reruns all five employer checks, searches all three A profiles using seeds 4511 and 8923, independently reconstructs selected ledgers, and exports results. `--reuse-search` replays saved controls with matching workbook checksum and search settings; it reruns validation/audit/export without claiming a new search. An edited advisor workbook can be supplied through `--workbook`; see the README.

The Excel workbook includes nine main strategy ledgers and three additional RMD/spending-only Hold ledgers, comparison, tax-channel decomposition, sensitivities, source evidence, independent audit, employer checks and assumptions. JSON files record exact chosen annual controls, inputs, full search evidence, original-policy replay and audit discrepancies. CSVs permit independent inspection. `prior_a_h1/` preserves the original 9.38% comparison and ledgers.

## Accounting conventions

Opening balances are January 1, 2026. Financial accounts all earn 6% nominal on opening balances; other property grows at 2.5%. Cash flows are at year end. Both December 31 deaths follow their year's transactions: first death 2049, survivor 2054. Filing becomes Single in 2050. Spouse rollover, mandatory owner distributions, SS claiming/survivor benefits, identical spending, taxable sales/basis and tax funding are explicit. There is no outside tax money or borrowing.

Inherited years are 2055–2064. Traditional distributions follow legal minimums when required, with additional schedule choices. Inherited Roth has no annual minimum and is fully withdrawn by year ten. Taxable inheritance transfers once to the heirs with stepped-up basis. Gifts maintain contribution basis and their growth remains in heirs' taxable accounts. All remaining taxable gains are realized at the terminal date in the base model. Earlier sales needed for tax/IRMAA realize proportional gains too. Annual full taxable realization and earlier Roth distributions are sensitivity cases.

Terminal nominal wealth is divided by `1.025**39` for January 1, 2026 purchasing power. The report distinguishes this from an end-2026 price base and discloses the 2.5% scale difference. Baseline heir income is consumed outside inheritance; only incremental inheritance tax/premiums reduce its wealth. Owner SS and spending are explicitly funded. Medicare base premiums are within spending; surcharges use the two-year MAGI lag.

The primary Hold comparator is strengthened by allowing early taxable IRA cash distributions retained in owner investments, without Roth conversion or gifts. Since employer interpretation of “Hold” needs confirmation, the report also presents RMD/spending-only holding with separately optimized heir withdrawals. Both pass independent replay. Read both comparisons before describing the conversion margin.

## Independent hand calculation: 2026 Household A, no conversion

Spouses are 65 and 63. Neither claims SS or owes an owner RMD. Ordinary IRA income is zero. Grown taxable investments are $1,272,000, with $700,000 basis. Each dollar sold realizes `572000/1272000` of gains. MA exemptions total $9,500. The sale needed for spending and MA tax is independently solved:

```
S = 160000 + .05 * (S * 572000 / 1272000 - 9500)
S = 163194.3059353386
Realized gains = 73386.1187067718
MA tax = 3194.3059353386
```

Federal deductions total $39,850: $32,200 standard, $1,650 aged and $6,000 temporary senior. MAGI remains below $150,000. Taxable ordinary income is zero and taxable gains $33,536.12 fall within the $98,900 zero-rate band. Manual and model federal tax are both $0, to the dollar. Tests additionally check nonzero ordinary income and NY worksheet examples.

## Required checks

The original five employer checks are rerun for all profiles, with detailed evidence in `validation.json` / `validation_by_profile.json`. Zero-tax equivalence retains common returns, spending and feasible funding. Flat-tax equivalence uses 25% tax, IRA withholding for conversions, nonzero 6% growth and controlled conditions removing early RMD/taxable-gain frictions. RBD checks distinguish death in the RMD-age year from death after April 1 the following year. Both IRA types empty by year ten. Year-by-year reconciliation is checked separately from the new source-based replay and terminal tax-opportunity-cost identity. No output equality is hardcoded.

The report states measured search gains and actual agreement with hypotheses. Broad finite/local searches are not global optimality proofs. Unspecified municipality, itemized deductions, dividend yield, IRA basis, ownership, historical MAGI and future law remain limitations. Social Security taxation and NIIT remain explicitly excluded. No independent human tax-professional review has occurred.
