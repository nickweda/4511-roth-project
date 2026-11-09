# Verified parameters and prototype assumptions

Checked November 9, 2026. Use source tax year, not execution year, when interpreting any parameter.

| Parameter / rule | Official source | Implementation |
|---|---|---|
| 2026 federal ordinary tax brackets, standard deduction, additional aged deduction | [IRS Rev. Proc. 2025-32, §§4.01 and 4.14](https://www.irs.gov/irb/2025-45_IRB) | `config/tax_2026.json`; single scenario supported; MFJ table provided for later extension |
| RMD start age cohorts | [IRS 2024 final and proposed RMD regulations](https://www.irs.gov/irb/2024-33_IRB) | External cohort configuration; 1959 age-73 proposed rule marked unverified and rejected by default |
| Owner and beneficiary divisor tables | [IRS Publication 590-B (2025), Appendix B, Tables I and III](https://www.irs.gov/publications/p590b) | `config/rmd_tables.json`; transcribed numerical tables |
| Death after RBD, designated beneficiary annual distributions and ten-year deadline | [IRS Publication 590-B, “Owner Died on or After Required Beginning Date” and “10-year rule”](https://www.irs.gov/publications/p590b) | Prior-year balance RMDs, Single Life decrement, terminal liquidation |
| RMDs cannot be converted | [IRS RMD FAQs](https://www.irs.gov/retirement-plans/retirement-plan-and-ira-required-minimum-distributions-faqs) | Separate owner cash RMD; conversion only from remaining funds |
| Qualified inherited Roth and no owner lifetime Roth RMD | [IRS Publication 590-B, Roth IRA and beneficiary sections](https://www.irs.gov/publications/p590b) | Require already satisfied five-year clock; inherited Roth distributed year 10 |

The sources are references, not runtime dependencies. Tables are stored locally and versioned. `verified` in parameter files refers only to the source data, not to projections or complete tax-return accuracy. Bracket indexing is a user assumption; default zero freezes published 2026 amounts through the illustrative horizon. No future IRS table is represented as published fact. The example begins in 2030, after the scheduled temporary senior deduction period; scenarios during that period are rejected until the phaseout is implemented.

Returns, net taxable growth, fixed death date, year-end flows, baseline-income consumption, and no estate exposure are modeling assumptions. All pretax IRA distributions and conversions are fully ordinary taxable income; no IRA basis or traditional IRA step-up is assumed. State, NIIT, capital gain, gift, estate, Social Security and Medicare interactions are deferred. See the ID-level gap analysis for exact scope.
