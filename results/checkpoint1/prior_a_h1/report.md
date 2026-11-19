# Household A / H1 — V2 checkpoint

Generated from the employer workbook. This is the A-H1 first checkpoint, not the completed V2 or 12-case deliverable.

Terminal date: December 31, 2064. Wealth is after modeled taxes, in January 1, 2026 purchasing power.

| Strategy | Real terminal wealth | Improvement over hold |
|---|---:|---:|
| hold | $5,821,508 | $0 (0.00%) |
| convert | $6,367,721 | $546,214 (9.38%) |
| gift | $6,189,845 | $368,337 (6.33%) |

Winning tested policy: **convert**.

Employer hypothesis: Holding competitive; conversion gain small.

The best tested annual conversion schedule exceeds holding in this A-H1 run. The result does not establish a general decision rule: MA estate tax, the survivor's single brackets, later heir taxes and tax funding all affect the comparison. Gifting removes future appreciation from the owner estate but incurs immediate owner income tax and leaves taxable investment gains with heirs.

All five required checks: PASS. The independent hand calculation gives $0 federal tax and $3,194.31 MA tax in 2026; see validation.json for the algebra and residuals.

Search: both heir withdrawal patterns; constant 12/22/24/32% conversion brackets; capped/uncapped gifts at six IRA fractions; one annual bracket-coordinate sweep. Best means best tested, not a certified continuous optimum. Infeasible gift policies are excluded with diagnostics.

Pending: NY/PA income and death taxes; A-H2/H3; the other nine cases; full comparison against hypotheses; death-age sensitivity; final one-page decision framework and paper. Paid-gift-tax estates and estate liquidity shortfalls are rejected pending additional rules.

No independent tax professional review has occurred. Federal/MA/FL source parameters were checked against official publications; all future tax projections and workbook ambiguities are disclosed in docs/v2_assumptions.csv and docs/v2_sources.md. These are scoped research calculations, not complete tax advice.

See docs/v2_checkpoint.md for timing, methodology, manual calculation and commands.

## Tax effects measured at the common terminal date

Each tax dollar is compounded forward at 6% to the terminal date and deflated to 2026 purchasing power. These are reductions in terminal wealth, not tax bills payable today. The sum independently reconciles each strategy to its zero-tax counterfactual.

| Tax effect | Hold | Convert | Gift |
|---|---:|---:|---:|
| Owner federal | $783,620 | $1,201,390 | $825,925 |
| Owner state | $377,695 | $539,038 | $475,745 |
| Heir federal | $1,106,477 | $123,510 | $1,090,919 |
| Heir state | $0 | $0 | $0 |
| IRMAA | $104,307 | $32,487 | $32,442 |
| Estate federal | $0 | $0 | $0 |
| Estate state | $477,330 | $406,789 | $56,062 |
| Gift tax | $0 | $0 | $0 |
| Total terminal tax effect | $2,849,429 | $2,303,215 | $2,481,092 |

This decomposition separates the owner tax paid sooner from the heir and estate taxes avoided later. Compare these measured effects before interpreting the employer hypothesis. Gains from one lower-bracket FL heir profile do not establish results for the NY profiles.

Annual bracket refinement enabled: True.
Relative to hold, conversions add $579,113 of owner income-tax effects while saving $982,967 in heir tax effects, $70,540 in estate tax effects and $71,820 in IRMAA effects, measured at the terminal date. Those components explain the reported improvement. The employer's 'small gain' hypothesis is not imposed as a constraint.
