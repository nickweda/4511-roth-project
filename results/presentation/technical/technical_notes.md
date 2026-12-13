# Technical architecture of the completed twelve-case workflow

This document explains the implementation as present on December 12, 2026. Equations below transcribe the executable accounting rules; they are not a replacement optimization formulation. Financial and tax descriptions refer to the implemented research assumptions, not a fresh legal review.

## 1. Executable dependency graph and model boundary

`scripts/run_twelve_cases.py::run(output)` loads the revised employer workbook through `scope_v2.load_workbook_scope()`. `Scope` holds `households`, `heirs`, `cases`, all nine worksheet snapshots and the workbook SHA-256. Its immutable `Person`, `Household` and `Heirs` records supply initial conditions. Owner income is Social Security, not wages/pensions; heir base income is fixed in real terms, per heir tax household. Two equal heirs have the same profile and birth year equal to the primary owner's birth year plus 30.

Each evaluation calls `engine_extended.simulate(h, heirs, Policy(...), hold_rmd_only=...)`. The simulator calls `engine_extended._settle`, `tax_v2.inherited_minimum`, `rmd_age`, and an `ExtendedTaxes` object. `ExtendedTaxes` inherits federal, MA, NY MFJ, RMD and Medicare functionality from `tax_v2.Taxes`, adding NY Single/estate, PA and estate-tax-on-IRD deduction behavior. Local JSON files provide ordinary tax brackets, NY MFJ parameters and RMD tables; some other parameters are constants inside tax functions.

`Policy` stores strategy, bracket, cap flag, fraction, heir pattern and optional schedules. `Result` holds `policy`, annual pandas ledger, nominal wealth and real wealth. Optional `owner_distribution_amounts`, `conversion_amounts`, `withdrawal_fractions` and `roth_fractions` exist in the simulator but **are not populated by the completed twelve-case runner**. `engine_extended.compare()` is also not called by this runner: its grid is different and must not be substituted when describing this experiment.

`docs/model.md` describes historical V1: an affine LP solved by SciPy HiGHS in `optimize.py`. The broader Household A experiment in `search_household_a.py` uses differential evolution and extra controls. Neither algorithm generates the twelve-case baseline. The active search is the finite grid and one conversion sweep in `run_twelve_cases.run`.

## 2. Notation and state

All balances and transactions are nominal dollars unless explicitly deflated. Opening state for calendar year \(t\) is the previous year-end state \(x_{t-1}\). A superscript \(+\) denotes the balance after growth but before transactions; a tilde denotes an intermediate balance within the year.

| Symbol | Implemented meaning |
|---|---|
| \(t,d,H,k\) | Calendar year, final owner's death year, terminal year \(H=d+10\), inherited year \(k=t-d\) |
| \(i,n_t,n_h\) | Owner index, number of owners alive in year \(t\), number of equal heirs \(n_h=2\) |
| \(r,\pi,f_t\) | Financial return .06, inflation .025, projection factor \(f_t=(1+\pi)^{t-2026}\) |
| \(T_{i,t},T_t\) | Individual traditional IRA and aggregate traditional IRA \(T_t=\sum_iT_{i,t}\) |
| \(R_t,C_t,B_t,P_t\) | Household Roth, taxable value, taxable basis and other estate property |
| \(G_t,GB_t\) | Aggregate heir taxable wealth and basis, including lifetime gifts |
| \(A_{i,t},D_s,Q_t\) | Cumulative taxable gifts by donor, frozen deceased-spousal unused federal exclusion (DSUE), remaining federal estate-tax-on-IRD deduction pool |
| \(m_t,m_k\) | Aggregate owner RMD or inherited traditional IRA minimum |
| \(c_t,g_t,e_t,w_k,v_k\) | Conversion, IRA-funded cash gift, additional owner IRA cash withdrawal, inherited traditional withdrawal and inherited Roth withdrawal |
| \(S_t,SS_t,Y_t\) | Owner spending, owner Social Security cash and base income per heir tax household |
| \(s_t,\alpha_t,z_t,\rho_t,L_t\) | Taxable sale, gain ratio, cash deposited, Roth funding draw and pre-Roth settlement surplus |
| \(F_t(o,a),U_t(o,a),M_t\) | Federal income tax, state income tax and Medicare surcharge; ordinary income \(o\), realized gains \(a\); status/ages/state are implicit arguments |
| \(E,E_F,E_S\) | Gross estate, federal estate tax and state death tax |
| \(p,b_t,q,J,\theta\) | Policy, annual bracket target, fixed gift fraction, real terminal wealth and all exogenous parameters |

Additional state includes filing status, alive set, owner/heir phase, gift taxes previously paid and owner/heir MAGI/status history. These are derived/accounting states, not decision variables. Survivor is represented by the alive set within the `owner` ledger phase; the ledger phase field is only `owner` or `heir`.

Abbreviations: RMD = required minimum distribution; RBD = required beginning date; SS = Social Security; MFJ = married filing jointly; MAGI = modeled modified adjusted gross income; IRMAA = Medicare income-related monthly adjustment amount; IRD = income in respect of a decedent; DSUE = deceased-spousal unused exclusion; LP = linear program; DP = dynamic programming; MIP = mixed-integer program. GB is the code's `heir_basis`, while B is `taxable_basis`.

## 3. Annual timing and state transitions (Diagrams A/B)

**Source: `engine_extended.simulate`, annual loop and owner/heir branches.** The loop is `range(2026, h.death_year+11)`. It snapshots opening values, calculates the owner flag, applies growth, then executes the owner or heir branch. It ends with family conservation, nonnegative state checks and ledger recording.

### Growth first

\[
T_{i,t}^{+}=(1+r)T_{i,t-1},\quad R_t^{+}=(1+r)R_{t-1},\quad C_t^{+}=(1+r)C_{t-1},
\]
\[
G_t^{+}=(1+r)G_{t-1},\qquad P_t^{+}=(1+\pi)P_{t-1}.
\]

Basis does not grow. New contributions, gifts and conversions occur at year end and first earn returns the next year. Property appreciation uses inflation, rather than the 6% financial return.

### Owner/survivor policy and RMDs

**Sources: `simulate`, `tax_v2.rmd_age`, `Taxes.deduction`.** Eligible owner RMDs are based on opening balances:

\[
m_{i,t}=T_{i,t-1}/\operatorname{Uniform}(\min(120,\mathrm{age}_{i,t})),
\]

otherwise zero. RMD age is 73 for the supported birth years before 1960 and 75 thereafter. Each RMD is deducted before any conversion or gift. Filing is MFJ while both are alive (including the first death year), Single afterward. Social Security follows claim ages and the survivor benefit rule; spending remains \(S_t=S_0f_t\), including after the first death.

Let \(\widetilde T_t=\sum_i(T_{i,t}^{+}-m_{i,t})\). For the gift strategy:

\[
g_t=\begin{cases}\min(q\widetilde T_t,19000 f_t n_h n_t),&\text{capped},\\q\widetilde T_t,&\text{uncapped}.\end{cases}
\]

The fixed fraction is applied to the post-growth, post-RMD IRA, not the initial balance. Each donor accumulates \(A_{i,t}=A_{i,t-1}+\max(0,g_t/n_t-19000f_tn_h)\). Conversion and gift are separate strategies, never simultaneous in this runner.

For conversion, `ceiling_error(amount)` calls `_settle` provisionally. It solves

\[
\max(0,m_t+c_t+e_t-\operatorname{deduction}(m_t+c_t+e_t,a_t))-K_t(b_t)=0,
\]

where \(K_t(b_t)\) is the indexed upper ordinary-taxable-income threshold corresponding to the selected federal rate. If the zero-conversion error is nonnegative, conversion is zero; if converting the entire remaining IRA still fits, all is converted; otherwise `brentq(..., xtol=1e-7)` finds the amount. A zero annual target means no conversion. The deduction and extra IRA funding depend on taxable-sale gains, so a simple bracket-room subtraction would not describe the code.

Voluntary removals are allocated proportionally across post-RMD spouse balances. Additional funding withdrawals are allocated proportionally again after policy removals. The aggregate pre-death equations in this baseline are:

\[
T_t=T_t^+-m_t-c_t-g_t-e_t,\qquad R_t=R_t^++c_t-\rho_t.
\]

This excludes the unused optional elective-distribution control and the flat-tax-test conversion withholding option. First-death rollover changes IRA ownership, not aggregate \(T_t\).

### Tax and spending settlement

**Source: `engine_extended._settle`.** For an owner taxable sale \(s_t\),

\[
\alpha_t=\max(0,1-B_{t-1}/C_t^+)\quad(C_t^+>0),\qquad a_t=\alpha_ts_t.
\]

The base-run owner surplus is

\[
L_t=m_t+g_t+SS_t+e_t+s_t-S_t-g_t-M_t-\mathrm{giftTax}_t
-F_t(m_t+g_t+c_t+e_t,a_t)-U_t(m_t+g_t+c_t+e_t,a_t).
\]

The gift appears in both IRA cash inflow and spending outflow: it leaves owner wealth and enters heir wealth. Conversion is ordinary income but not owner cash inflow. Taxable-first settlement uses available IRA cash funding if sale of all taxable assets is insufficient; otherwise it finds the required taxable sale. `brentq` solves scalar sale/tax and extra-withdrawal/tax equations where bracketed. Remaining deficit draws Roth funds; if Roth is insufficient, raise `FundingError`.

\[
z_t=\max(0,L_t),\quad \rho_t=\max(0,-L_t),\quad
C_t=C_t^+-s_t+z_t,\quad B_t=B_{t-1}-s_t(1-\alpha_t)+z_t.
\]

Under Hold, `_settle` receives zero available traditional IRA for extra funding, so \(e_t=0\); it can still use taxable assets and Roth. Under Convert/Gift, needed extra taxable IRA withdrawals may occur. The funding order is fixed, not independently optimized.

Before death processing, the lifetime gift updates \(G_t=G_t^++g_t\), \(GB_t=GB_{t-1}+g_t\). No annual tax on unrealized gift-account appreciation is imposed in the baseline.

### Heir window

**Sources: `simulate`, `tax_v2.after_rbd`, `inherited_minimum`.** The first inherited year is the year after final death. The code grows the remaining household taxable cash before transferring it once into \(G\) and transferring its basis into \(GB\); it does not double-count this inheritance.

For post-RBD deaths and \(k=1,\dots,9\),

\[
\ell_1=\max(\operatorname{Single}(\mathrm{heirAge}_{d+1}),\operatorname{Single}(\mathrm{ownerAge}_d)-1),\quad
m_k=T_{t-1}/\max(1,\ell_1-(k-1)).
\]

Table ages are capped at 120. RBD is April 1 after the RMD-age year; December 31 death is post-RBD if `death_year >= birth + rmd_age(birth) + 1`. Otherwise minimums in years 1–9 are zero. The year-ten minimum function returns zero because full liquidation supersedes it.

\[
w_k=\begin{cases}
\min(T_t^+,\max(m_k,T_t^+/(11-k))),&\text{even},\ k<10,\\
\min(T_t^+,m_k),&\text{RMD/lump},\ k<10,\\
T_t^+,&k=10.
\end{cases}
\]

\(v_k=0\) for \(k<10\), and \(v_{10}=R_t^+\). Then \(T_t=T_t^+-w_k\), \(R_t=R_t^+-v_k\). Income taxes are incremental over each heir household's fixed real base income, \(Y_t=Y_0f_t\). If necessary, the simulator sells heir taxable investments to fund incremental taxes and premiums; sale/tax circularity again uses `brentq`. In year ten it sells the entire taxable account. If \(\widetilde G\) and \(\widetilde {GB}\) are its value and basis after growth/estate transfer but before the heir sale, the update is

\[
a_t=s_t\max(0,1-\widetilde {GB}/\widetilde G),\quad
z_t=w_k+v_k+s_t-\Delta F_t-\Delta U_t-\Delta M_t,
\]
\[
G_t=\widetilde G-s_t+z_t,\qquad
GB_t=\widetilde {GB}-s_t(1-\alpha_t)+z_t.
\]

Here \(\Delta F_t,\Delta U_t,\Delta M_t\) are aggregate incremental heir income tax and IRMAA. A negative funded deposit beyond tolerance raises `FundingError`. Heir baseline income is consumed outside tracked inheritance wealth; there is no modeled heir spending out of the inheritance.

## 4. Objective and feasibility

**Source: `simulate` return block; `run_twelve_cases.run` comparisons.** For a policy \(p\),

\[
J(p)=\frac{G_H+C_H+P_H}{(1.025)^{H-2026+1}}.
\]

In this baseline, \(C_H=P_H=T_H=R_H=0\): property was liquidated and taxable estate proceeds transferred earlier, and both inherited IRAs are emptied in year ten. Thus \(J(p)=G_H/(1.025)^{H-2025}\). At the terminal year \(s_H=\widetilde G\), so \(G_H=\widetilde G+w_{10}+v_{10}-\Delta F_H-\Delta U_H-\Delta M_H\). This includes all modeled terminal liquidation tax; it is not pretax wealth with a later unspecified haircut. No post-horizon premium liability is reserved. The denominator counts 2026 as the first growth year, placing results in January 1, 2026 purchasing power.

The search computes \(p_s^*=\arg\max_{p\in\mathcal P_s^{tested,feasible}}J(p)\) for strategy \(s\), then compares those three values. This notation describes the implementation's sampled-policy ranking, not a solved continuous constrained program. Household terminal years are A 2064, B 2059, C 2051, D 2056; common date means common **within a case**.

There is no optimizer constraint matrix. Policy guards, balance arithmetic, funding roots and simulator exceptions impose feasibility. RMDs are explicitly deducted before conversion. Policy amounts are bounded by IRA availability; gifts may be capped by annual exclusion. Owner/heir spending and tax obligations must be funded without borrowing. Hold disallows elective owner IRA cash withdrawals. Both inherited IRA types must be empty by year ten.

`simulate` rejects family or owner conservation errors exceeding $0.02 and any account/basis below −$0.02. Terminal IRA clearance tolerance is $0.02. The runner separately checks residuals, continuity, and Hold distributions (difference from required distributions below $0.01). Unsupported paid-gift-tax estates raise `NotImplementedError`; estate liquidity shortfalls raise `FundingError`. The runner catches only these two exception types as rejected policies; other exceptions/assertions stop execution. No relaxation is silently applied.

## 5. Exact search and computational cost (Diagram C)

**Source: `scripts/run_twelve_cases.py::run`, nested loops and `evaluate`.** For each of twelve cases:

1. For each of the two inherited patterns, simulate one Hold, four Convert bracket targets (12%, 22%, 24%, 32%) and eighteen Gift settings (capped/uncapped × nine fractions: .0025, .005, .01, .025, .05, .1, .2, .5, 1). Initial evaluations = \(2(1+4+2\times9)=46\). These are parameter tuples, not necessarily distinct realized dollar schedules.
2. Append each feasible `Result` to `candidates`; log the case, label and reason for rejected candidates. Select the best feasible result in each strategy by `real`. There is no fallback if an entire strategy has no feasible candidate.
3. Start `current` at the best conversion policy; create a length-\(N=d-2026+1\) target list repeating its bracket. Its chosen inherited pattern stays fixed during refinement.
4. Visit each owner-year coordinate once, in chronological order. Visit bracket values `[0, .12, .22, .24, .32]`; skip only if the candidate value equals the **current** `targets[i]`. Copy targets, replace that coordinate, and simulate the full policy. Accept immediately only if feasible wealth exceeds the current wealth by $0.01. Accepted changes affect subsequent trials and years.
5. Store `current` as the final Convert result. Hold and Gift receive no further refinement; compare their best initial-grid policies against the refined Convert policy. Export the selected policies and ledgers.

**Trial-count nuance:** the skip condition is reevaluated against a mutable target list. If an improvement changes the current coordinate before its original bracket is visited, that bracket is evaluated too. Therefore the sweep performs **4–5 evaluations per owner year**, not necessarily exactly four.

| Household | Owner years N | Initial + refinement main calls per case | Three heir profiles |
|---|---:|---:|---:|
| A | 29 | 162–191 | 486–573 |
| B | 24 | 142–166 | 426–498 |
| C | 16 | 110–126 | 330–378 |
| D | 21 | 130–151 | 390–453 |
| Total | — | — | 1,632–1,902 |

These are code-derived bounds, not observed logged evaluation counts. The runner also makes nine no-691(c) saved-policy calls for B (three profiles × three strategies). The separate sensitivity script makes 108 calls (36 retained policies × baseline plus two alternatives), with no optimization.

Let \(C_{sim}(L)\) denote the cost of a simulation of \(L=N+10\) years, including tax-funding roots. Main search cost per case is \(O((46+5N)C_{sim}(N+10))\). If scalar roots have bounded cost, this is quadratic in the number of owner years. Conversion roots call `_settle`, which itself can solve funding roots; actual work depends on tolerances and tax/funding conditions. No single fixed root-iteration count is recorded. The runner retains every feasible annual ledger in `candidates`, so candidate storage is \(O((46+5N)(N+10))\) rows per case, rather than only three ledgers in memory.

This is **grid search plus greedy coordinate refinement**. SciPy `brentq` supplies scalar root finding inside simulation, not a SciPy minimization method. There is no dynamic programming, mixed-integer program, HiGHS call or differential-evolution call in this workflow. The limited policy family, fixed withdrawal patterns, one chronological sweep, immediate local acceptance and tax cliffs leave untested schedules and combinations. No global bound/certificate exists.

## 6. Tax and inheritance detail (Diagram D)

**Federal income tax — `Taxes.federal`, `Taxes.deduction`, `progressive`.** Define deductible amount \(D_t(o,a)\), taxable ordinary income \(u=\max(0,o-D_t)\) and taxable gains \(v=\max(0,a-\max(0,D_t-o))\). The implementation computes

\[
F_t(o,a)=\operatorname{OrdinaryTax}_t(u)+\operatorname{CGTax}_t(u+v)-\operatorname{CGTax}_t(u).
\]

`progressive` slices income by marginal brackets. Ordinary thresholds, standard/aged deductions and gain thresholds are projected from 2026. The additional temporary senior deduction applies through 2028, with the implemented statutory phaseout and unindexed $6,000/$150,000/$75,000 terms. Traditional IRA distributions and conversions are ordinary income; SS is cash flow but excluded from modeled taxable income/MAGI by scope. Qualified Roth treatment is assumed.

**State income tax — `Taxes.state`, `ny_heir`, `ExtendedTaxes.state`.** FL is zero; MA uses 5% and the 4% surtax after exemptions; PA taxes realized gains at 3.07% while eligible owner IRA income/conversions are exempt. NY uses Single/MFJ schedules and income-based recapture. Owner NY pension exclusion is allocated by individual RMDs and proportional voluntary IRA movements, up to projected $20,000 per owner. The inherited NY exclusion shares the decedent's projected $20,000 across two heirs. No municipal taxes are included. These describe code behavior for the supplied profiles.

**IRMAA — `Taxes.irmaa`, `simulate` history.** Part B/D surcharge tiers are steps based on modeled MAGI and filing status from two years earlier, with projected thresholds and premiums for the payment year. Both eligible owner spouses are counted; one person per heir tax household is assumed for Medicare eligibility. Missing owner MAGI history defaults to zero; missing heir history defaults to base income. Heirs pay incremental IRMAA relative to base income, multiplied by two. Model MAGI excludes SS and the 691(c) itemized deduction; no surcharge after the terminal horizon is accrued. Base premiums are included in spending.

**First death — `simulate`.** The decedent's IRA rolls into the surviving spouse's account; taxable basis increases by half the unrealized gain, \(B\leftarrow B+(C-B)/2\). Frozen portability is \(D_s=\max(0,15000000f_t-A_{decedent,t})\). Full spousal transfer, equal taxable ownership and portability election are assumptions. No first-death estate tax is charged. Household C skips this stage.

**Final death — `Taxes.estate`, `ExtendedTaxes.estate`, `ny_estate`, `simulate`.** After annual income-tax funding, gross estate is \(E=T+R+C+P\). MA uses its implemented estate table and credit; NY uses its exclusion/105% cliff with truncation in the phaseout; PA uses 4.5% of included property plus the current death-year gift addback above $3,000 per child. Federal estate tax follows the implemented 40% excess-base expression with state death-tax deduction, lifetime taxable gifts and frozen DSUE; paid gift tax credits appear in tax functions but any estate with gift tax paid is rejected by this simulator. PA's extra gift-addback state charge adjusts federal estate tax as coded. Baseline state amount indexing is a projection, not a claim of statutory indexing.

Estate obligations must fit within \(C+P\). Then \(C\leftarrow C+P-E_F-E_S\), \(P\leftarrow0\), \(B\leftarrow C\). No traditional IRA step-up occurs. Terminal death thus liquidates other property and steps up the net taxable inheritance; IRA tax gross-up to fund estate obligations is not implemented.

**691(c) — `simulate`, `ExtendedTaxes.deduction`.** The starting IRD pool is \(Q_d=\max(0,E_F(E)-E_F(E-T))\), using the estate function with the same lifetime gift/DSUE assumptions. For inherited distributions, deduction \(q_k=Q_{t-1}w_k/T_t^+\) if the grown traditional balance is positive, and \(Q_t=Q_{t-1}-q_k\). Here \(q_k\) is an IRD deduction, distinct from the gift fraction \(q\). It is split equally between heirs. It changes federal itemized deductions, not MAGI/NY AGI. The itemized alternative is limited by the modeled section 68 rule and compared with standard deductions; it is not simply added to the standard deduction. No other IRD assets or general itemization are modeled.

**Heir incremental tax — `simulate::heir_tax`.** For a given aggregate inherited distribution \(w_k\) and aggregate realized gains \(a\),

\[
\Delta F_t=2\{F_t(Y_t+w_k/2,a/2;\mathrm{IRD}/2)-F_t(Y_t,0)\}.
\]

The analogous state difference uses its applicable inherited pension exclusion, without the federal itemized IRD adjustment. Gift cash has contribution basis equal to its cash value; taxable appreciation is realized on necessary sales and final liquidation. The baseline has no interest/dividend yield, annual turnover tax or tax-lot accounting.

## 7. Validation and saved evidence

The 2026 employer workbook's nine sheets supply the current scope, hypotheses and five conceptual checks. Workbook validation status cells are a template, not evidence that executable checks ran. `test_v2.py` and `validation_v2.py` contain the earlier A-focused hand-tax, zero/flat-tax, RBD and accounting checks. They must not be described as an independent full tax audit of the extension.

`test_extension.py` adds all-household/profile accounting and RMD-only Hold tests, zero-tax cases, PA income, NY Single/cliff, IRD behavior and A-equivalence checks. The checkpoint report records 141 tests; these were not rerun for this presentation. `prepare_checkpoint2.run` reconstructs selected estate, IRD, PA, NY owner and terminal-wealth formulas without calling production tax functions. The saved `verification.json` reports 621 checks, all passed, maximum error $0.000000005588. It does not independently reconstruct every federal/heir tax or Medicare calculation. `test_checkpoint2_review.py` includes a deliberate PA tax corruption detection case.

`run_twelve_cases.run` independently recomputes per-year family conservation and opening/ending continuity from each retained ledger. In the family identity gifts cancel as internal transfers:

\[
\text{ending family}=\text{opening family}+\text{investment growth}+SS-\text{spending}-\text{all modeled taxes/premiums}.
\]

The separate owner identity subtracts gifts leaving owner wealth. Saved comparison values show Convert leading in A/C/D and Gift in B across all heir profiles. These are finite-search results conditional on assumptions; workbook expectations were not optimization targets.

`checkpoint2_sensitivity.run` replays saved controls for baseline, fixed state amounts and no-691(c). The state flag also changes MA personal exemption indexing; it is not a pure estate-only perturbation. These 108 evaluations are not reoptimized. No new twelve-case death-age, investment-return or stochastic study is claimed.

## 8. Limits and presentation interpretation

Returns and death dates are deterministic; annual year-end timing abstracts from within-year events. Owner spending remains unchanged in real terms after the first death. There are two identical equal heirs, no trusts or hybrid strategy, no owner wage/pension income, no future heir retirement/marital change, no general itemization, no SS taxation, NIIT, AMT or municipal tax. Taxable growth is appreciation-only. Qualified Roth status is assumed. Estate liquidity shortfalls and gift-tax-paid estates are rejected. Future tax amounts use documented projections rather than future published tables. No global optimality or complete independent tax audit is claimed.

The four diagrams are views of the same implementation, with equations expanded here to keep slides readable. SVG labels remain editable text; PowerPoint uses native shapes, individual editable text boxes and connector segments, including plain-text equations. Mermaid files encode the same logical nodes/edges but use automatic layout, so they need not reproduce the exported slide geometry. The 4K PNGs and SVGs share the slide scene definitions. No expensive model/search run was needed to establish these architectural claims.
