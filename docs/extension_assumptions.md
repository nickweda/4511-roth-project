# Twelve-case deterministic baseline: assumptions and sources

Date: December 5, 2026. This is a local research extension, not an employer-approved tax opinion. Existing A report and V2 engine are preserved. New implementation: engine_extended.py, tax_extended.py, run_twelve_cases.py and test_extension.py.

## Scope and comparison

- All 4 workbook households x 3 heir profiles; three separate pathways, not hybrids.
- Use workbook balances, basis, spending, birth/death ages, incomes, statuses and states without alteration. All owners retired; two equal adult heirs; primary owner's birth year +30.
- Same 6% nominal return, 2.5% inflation, identical spending; no moving state. Annual growth occurs before end-year flows. Death December 31. Compare final surviving owner's death +10, with end-year wealth divided by 1.025**(terminal_year-2026+1).
- Common finite search across all twelve cases: four conversion bracket targets plus a one-pass annual bracket refinement; capped/uncapped gifts at nine fixed fractions; even or RMD-then-lump heir withdrawals. These are feasible tested schedules, not global optima. The broader historical A search is not pooled with the new baseline.
- RMD-only Hold is mandatory, with taxable assets then Roth available for spending/taxes; infeasible if those plus RMD are insufficient. No discretionary owner IRA withdrawals under Hold.
- Baseline spending remains constant in real terms after first death. Survivor keeps larger Social Security benefit. Equal taxable ownership and outright US-citizen spousal transfers, no first-death taxable bequests. Portability elected; no prior taxable gifts. Fully pretax federal/MA IRA basis.

## New state assumptions and rules

- C / PA: owner retirement IRA withdrawals and direct Roth conversions treated as eligible exempt retirement income. Taxable securities gains taxed at 3.07%, no PA standard deduction. No PA heirs in these inputs. All specified estate assets (including retirement accounts for the elderly decedent) assumed taxable to adult direct descendants at 4.5%; no debts, charitable exclusions, farmland exemptions or early-payment discount. Only current death-year gifts included in the one-year addback under end-year timing, net of $3,000 per child; that $3,000 is not indexed.
- D / NY: state income tax includes both 2026 MFJ and Single published schedules and tax-benefit recapture. Per-owner $20,000 pension exclusion includes qualifying conversions; income is allocated by individual RMD plus proportional allocation of remaining IRA movements. All owners are over eligibility age. No NYC/Yonkers tax, dependents or other private pensions. Dollar exclusions indexed by model inflation as a projection.
- NY estate: 2026 $7.35m basic exclusion and 105% cliff with published table and four-decimal truncation in estate-credit phaseout. No state portability. State dollar amounts indexed in the baseline as a model projection, not asserted statutory indexing for every amount. NY gift-addback statute currently applies to deaths before January 1, 2032; D dies later, so no NY lifetime-gift addback in the supplied base case. Extending that sunset would be a separate legislative scenario.
- Other property is held in the owner's state and assumed fully included in the estate; grows at inflation, then liquidated at final death with basis step-up. Estate tax funded from taxable cash/property; no borrowing or IRA estate-tax gross-up. A policy requiring the latter is rejected and logged.

## Estate-taxable B and 691(c)

- Include a federal 691(c) deduction for estate tax attributable to traditional IRA income. Compare federal estate tax with and without the remaining traditional IRA under the same model; allocate resulting deductible estate tax in proportion to distributions of inherited account units, so postdeath growth does not create extra deduction.
- The deduction is an itemized deduction, not an extra deduction on top of the standard deduction. Select the higher modeled deduction, allowing no other itemized expenses, and apply the modeled section 68 limitation at the top bracket. Does not reduce modeled MAGI or NY AGI. A no-691(c) same-controls sensitivity is provided; results are not reoptimized.
- This model treats the traditional IRA as the only IRD item. No debts attributable to IRD, alternate valuation, trusts, multiple types of IRD or inherited annuities. Verify with a tax professional before making client recommendations.
- Original V2 gift-tax accounting and portability retained. Policies producing gift-tax-paid estates remain rejected pending a complete three-year inclusion/credit implementation; they are not treated as zero-tax. In the finite base run, retained winners paid no gift tax. Infeasible candidate schedules are saved in rejected_policies.csv.

## Retained simplifications

- Start-year MAGI history assumed below IRMAA thresholds. One Medicare-eligible individual per heir tax household because heir-spouse age unspecified. Owner spouses each modeled. No premium cost after terminal date.
- Appreciation-only taxable portfolios, gains taxed on sales and terminal liquidation; no dividends/interest yield, tax-loss harvesting or gain lots. State and federal rates projected from 2026; statutory sunsets not otherwise forecast unless documented. No SS taxation, NIIT, AMT, trusts, random markets/mortality or hybrid strategies.
- A/B/C/D heirs are taxed incrementally relative to their base income. Fixed real income; no future heir retirement or marital changes. Qualified Roth treatment assumed under semester exclusions.
- 139 implementation tests pass. The 36 winning annual ledgers satisfy independent arithmetic balance/continuity checks. Full independent tax replay for newly added B/C/D has NOT been implemented. Do not describe them as having passed the older A-only independent tax audit or all five household-specific manual employer checks.

## Primary sources checked

- NY 2026 IT-2105-I, Single/MFJ schedules, recapture, deductions: https://www.tax.ny.gov/pdf/2026/inc/it2105i_2026.pdf
- NY Roth conversion/pension exclusion: https://www.tax.ny.gov/pdf/memos/income/m98_7i.pdf (p.5); https://www.tax.ny.gov/pit/file/information_for_seniors.htm
- NY 2026 estate exclusion, sunset and credit phaseout: https://www.tax.ny.gov/forms/current-forms/et/et706i.htm
- NY estate tax table, ET-706 p.6: https://www.tax.ny.gov/pdf/current_forms/et/et706_fill_in.pdf
- PA retirement income: https://www.pa.gov/agencies/revenue/forms-and-publications/pa-personal-income-tax-guide/gross-compensation
- PA conversions: https://revenue-pa.custhelp.com/app/answers/detail/a_id/274
- PA personal income tax rate: https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/rev-581.pdf
- PA inheritance rates: https://www.pa.gov/agencies/revenue/resources/tax-types-and-information/inheritance-tax
- PA gift addback Schedule G: https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/inheritancetax/documents/rev-1737-6.pdf
- Federal IRD deduction: https://www.govinfo.gov/content/pkg/CFR-2025-title26-vol10/xhtml/CFR-2025-title26-vol10-sec1-691c-1.html
- Itemized-vs-standard and section 68: https://uscode.house.gov/us/usc/t26/subtitleA-chapter1-subchapterB.html (see applicable sections; canonical title pages may vary).
- Federal gift-tax three-year inclusion: https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleB-chap11-subchapA-partIII-sec2035.htm

Existing A/federal/MA sources remain in docs/v2_sources.md. Hypotheses from the workbook are preserved in comparison.csv, not used as optimization targets.

## Checkpoint 2 update — December 8, 2026

141 automated tests pass. scripts/prepare_checkpoint2.py adds 621 selected independent formula/ledger checks (all pass within $0.03). These cover MA and federal terminal estate tax with taxable gifts/frozen DSUE, the 691(c) deduction pool allocation, PA owner gains tax and descendant inheritance tax including current-year gift addback, NY D owner income tax/pension allocation and below-exclusion estate status, and terminal real wealth. They do not independently replay every federal income-tax, IRMAA, heir tax, RMD or state boundary calculation. No external tax-professional review has occurred.

Three same-controls scenarios replay all 36 pathways: baseline, unindexed state estate amounts (also MA income exemption amounts through the existing index_state_fixed flag), and no 691(c). Controls are not reoptimized. All remained feasible; see reports/checkpoint2/sensitivity_winners.csv for rankings. Published 2026 parameters are separated from long-run projections. Prior 139-test statements describe the earlier snapshot.
