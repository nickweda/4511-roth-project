# How the implemented model works

Prepared December 12, 2026. Scope: the completed twelve-case checkpoint extension, not the historical V1 solver or broader Household A search.

## Five stages

1. **Model Inputs.** The employer workbook supplies four households and three heir profiles, including balances, taxable basis, income, spending, ages and fixed death assumptions. Stored tax parameters and documented projections supply federal/state income and estate rules, a 6% nominal financial return and 2.5% inflation; other estate property grows with inflation.
2. **Financial Simulation Engine.** The engine tracks annual accounts and basis, investment growth, identical owner spending, required distributions, funded taxes and Medicare surcharges. It models spousal rollover where applicable, estate transfers and both heirs' ten-year inherited IRA window, including reinvested gifts and distributions.
3. **Optimization Engine.** A finite policy grid tests conversion bracket targets, capped/uncapped IRA-funded gifts and two inherited withdrawal patterns, followed by one annual conversion refinement sweep. Every candidate runs through the simulation; the search retains the best feasible tested policies subject to spending/tax funding, RMDs, available assets and year-ten IRA clearance.
4. **Strategy Comparison.** Hold, Convert and Gift are ranked by combined after-tax terminal wealth of both heirs, including terminal taxable liquidation. Each case uses the same date for all three strategies—final owner's death plus ten years—and converts wealth to January 1, 2026 purchasing power.
5. **Final Outputs.** Saved results provide a leading strategy for each of twelve cases, dollar/percentage gains over Hold, and 36 annual policy ledgers; separate sensitivity scripts replay saved policies under alternative assumptions. The accompanying one-page advisor framework summarizes these results for the presentation and is not an automated model output.

## Approximately 60-second presentation script

“Start on the left with four households and three heir profiles: twelve cases. We load their accounts, income, spending, ages and estate exposure, alongside tax rules and fixed return and inflation assumptions.

The simulation follows each family annually, calculating growth, spending, required distributions, taxes, spousal inheritance and estate transfers. It then follows the heirs through their ten-year inherited IRA window.

The optimization engine sends candidate conversion, gifting and withdrawal policies into that simulation and receives after-tax wealth and funding results. It tests a finite policy grid, then refines conversion targets one year at a time. These are the best tested policies, not proven global optima.

We compare holding, converting and gifting at the same terminal date within each case, in 2026 purchasing power. Outputs are twelve winners, gains over holding, annual schedules and sensitivity replays. The advisor framework translates those findings into a discussion guide.”

## Differences between the requested diagram and implementation

| Requested concept | Actual implementation and diagram treatment |
|---|---|
| Optimization of decision amounts and schedules | The twelve-case runner uses a finite grid and one annual conversion coordinate sweep. It does not solve for globally optimal continuous schedules. Conversion amounts follow bracket targets; gifts follow a fixed balance fraction, optionally capped at annual exclusions. |
| Inherited IRA withdrawal schedules | Search chooses between even remaining-window withdrawals (subject to minimums) and RMDs followed by a year-ten lump sum. Independent annual withdrawal fractions supported elsewhere are not searched in this twelve-case run. Inherited Roth is held until year ten. |
| Withdrawal sequencing optimization | Owner spending/tax funding uses the implemented taxable-first order, then additional traditional IRA where permitted, then Roth. This sequence is not optimized in the twelve-case search; Hold prohibits discretionary owner IRA withdrawals. |
| “Winning” strategy | Means the best feasible tested policy, conditional on the documented assumptions. The historical LP and the more extensive Household A differential-evolution search are separate experiments and are not part of this twelve-case workflow. |
| A common terminal date | Common across the three strategies within each case. Household terminal years differ: A 2064, B 2059, C 2051 and D 2056. All use January 1, 2026 purchasing power. |
| Sensitivity analysis | Existing twelve-case sensitivities replay saved controls with state amounts held fixed or without the federal estate-tax-on-IRA-income deduction (section 691(c)); they do not reoptimize. The state flag also changes MA income exemption indexing. No completed twelve-case death-age ±5, return or Monte Carlo study is implied. |
| One-page advisor decision framework | No standalone automated framework was found in the twelve-case outputs. The supplied advisor framework is a new editorial summary of existing results, clearly labeled as such. |
| All tax rules / estate exposure | The diagram refers to implemented rules for the supplied MA/PA/NY owner and FL/NY heir cases. Social Security taxation, NIIT, municipal taxes, broader itemization and hybrids are excluded. Paid-gift-tax estates and estate liquidity shortfalls requiring IRA tax gross-up are rejected rather than modeled as feasible. |
| Full completed-model validation | Saved accounting and selected independent formula checks support the research results; they are not a full independent tax replay of all twelve cases or external tax review. Historical A-only audit claims are not extended to B/C/D. |

## Reading the diagram

Gray identifies inputs and outputs; blue identifies financial calculations; teal identifies policy decisions and search. The two arrows between stages 2 and 3 represent candidate evaluation and feedback, not two independent sequential engines. Stage 3 passes the selected strategy policies to stage 4 together with their simulated wealth values. Inputs also define the search choices and constraints.

The SVG and PNG use a manually arranged, slide-specific rendering of the same graph in `architecture.mmd`; no Mermaid rendering software is required to insert them into PowerPoint. Use the SVG for scalable text and lines, or the 3840 × 2160 PNG for image compatibility. Both use a white background and a 16:9 canvas. The PNG and SVG contain identical content.

## Source evidence

- `data/ProjectC_Scope_and_Sample_Data_v2.xlsx`: all nine worksheets; authoritative requirements, input households, heir profiles and hypotheses. The older 90-variable workbook is historical context.
- `src/rothopt/scope_v2.py`: input loading, fixed death years, two equal heirs and 30-year age gap.
- `src/rothopt/engine_extended.py`: funded annual simulation, account/basis transitions, spouse/estate transfers, heir distributions and terminal real wealth. `tax_extended.py` extends `tax_v2.py` for PA, NY and the estate-tax-on-IRD deduction.
- `scripts/run_twelve_cases.py`: actual twelve-case candidate grid, refinement loop, RMD-only Hold control, rankings and annual exports. Its grid differs from the unused `engine_extended.compare` helper.
- `reports/checkpoint2/comparison.csv`: all 36 strategy wealth values and gains over Hold. `winner_runner_up.csv` instead measures the gap over second place; that is a different denominator.
- `reports/checkpoint2/restore_checkpoint2.py`: checksum-verified embedded archive with all 36 saved annual ledgers and policy controls. Read in memory; no existing results were restored or overwritten.
- `scripts/checkpoint2_sensitivity.py`, `reports/checkpoint2/same_controls_sensitivity.csv` and `sensitivity_winners.csv`: saved-policy robustness checks.
- `docs/extension_assumptions.md`, `reports/checkpoint2/Checkpoint2_Report.html`, `verification.json` and `targeted_tax_review.csv`: assumptions, research scope and selected check evidence.
- Historical model, optimization, search, audit, validation, benchmark and export modules, tests and earlier documentation were reviewed to distinguish legacy workflows from the completed twelve-case extension. Earlier A-only coverage statements in README/docs are superseded for this task by the extension code and checkpoint 2 evidence.

`review_evidence.json` records source hashes and checks performed for this presentation. Only files under `results/presentation/` were created. No financial model or optimization code was changed, and no strategy search was rerun.
