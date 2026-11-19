> Historical V1 reference. The active requirements and priorities are in [V2 gap analysis](v2_gap_analysis.md).

# Workbook coverage (generated)

Partial coverage is not full Core compliance. Deferred includes workbook Core variables intentionally postponed by the requested V1.

| ID | Variable | Priority | V1 status | Scope / gap |
|---|---|---|---|---|
| 1 | Owner age (and spouse age) | Core | partial | Owner age only; spouse deferred |
| 2 | Filing status and transition to single at first death | Core | partial | Single filing only; transitions deferred |
| 3 | Owner and spouse mortality (year of death) | Core | partial | Fixed owner death year; spouse and mortality deferred |
| 4 | Health adjustment to life expectancy | Phase 2 | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 5 | Pre-tax IRA / 401(k) balance by spouse | Core | partial | One fully pretax IRA; spouse accounts deferred |
| 6 | Existing Roth balance and first-Roth year | Core | implemented | Existing Roth and first-Roth year; qualification guard |
| 7 | Taxable brokerage balance | Core | partial | Cash-like taxable account with exogenous net return; securities deferred |
| 8 | Cost basis of taxable assets | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 9 | After-tax basis in IRAs (Form 8606) and the pro-rata rule | Optional | unsupported | Outside planned household V1/Phase 2 implementation; future extension |
| 10 | Other assets in the gross estate (home, business, insurance, trusts) | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 11 | Wages / self-employment income until retirement | Core | partial | Exogenous ordinary owner income path; no employment model |
| 12 | Retirement date | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 13 | Social Security benefit and claiming age (each spouse) | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 14 | Pension / annuity income (with survivor %) | Core | partial | Pension can enter ordinary income; survivor benefit deferred |
| 15 | Spending need (after-tax) | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 16 | Other ordinary income (interest, rental, K-1) | Phase 2 | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 17 | Itemized deductions (SALT, mortgage, charitable) | Phase 2 | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 18 | Annual charitable giving and QCD use | Optional | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 19 | Owner state of residence (and any planned move) | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 20 | Number of heirs and allocation % | Core | partial | Exactly one heir receives 100% |
| 21 | Heir age and age gap to owner | Core | implemented | Owner/heir ages and age gap |
| 22 | Heir earned-income path during the 10-year window | Core | implemented | Scalar or ten-year ordinary income path |
| 23 | Heir filing status | Core | partial | Single status only |
| 24 | Heir state of residence | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 25 | Beneficiary classification (EDB vs. non-EDB, spouse first) | Core | partial | Adult non-EDB only; spouse, disability and other EDB cases excluded |
| 26 | Trust as beneficiary (conduit vs. accumulation) | Optional | unsupported | Outside planned household V1/Phase 2 implementation; future extension |
| 27 | Heir's other deductions / credits subject to AGI phaseouts | Optional | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 28 | Heir's investment return and tax drag on gifted / inherited taxable assets | Core | partial | Heir net taxable return assumption; no endogenous drag |
| 29 | Heir's terminal horizon (when wealth is measured) | Core | partial | Common terminal date fixed to death year + 10 |
| 30 | Ordinary income brackets by filing status (indexed) | Core | partial | Federal ordinary brackets with assumed indexing; no spouse transitions |
| 31 | Standard deduction (incl. age-65 additional) | Core | implemented | Standard and age-65 additional deduction |
| 32 | Temporary senior deduction (65+) and its MAGI phaseout | Phase 2 | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 33 | LTCG / qualified dividend brackets (0/15/20%) | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 34 | Net Investment Income Tax (3.8%) thresholds | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 35 | Taxation of Social Security (provisional income thresholds) | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 36 | SALT cap and high-income phase-down | Phase 2 | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 37 | AMT exemption and phaseout | Optional | unsupported | Outside planned household V1/Phase 2 implementation; future extension |
| 38 | Future tax-rate regime / legislative scenario | Core | partial | External tax file; projected fixed rates, no year-specific regime path |
| 39 | Bracket inflation indexing (CPI-U chained) | Core | implemented | Configurable deterministic annual bracket/deduction indexing |
| 40 | State income tax schedule (owner and heir states) | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 41 | State retirement income exclusions | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 42 | State surtaxes (e.g., MA 4% over threshold) | Phase 2 | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 43 | State estate / inheritance tax (exemption, rate, cliff) | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 44 | State gift tax / gift add-back rules | Phase 2 | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 45 | IRMAA tiers (Part B & D), 2-year MAGI lookback | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 46 | ACA premium tax credit (pre-65 retirees) | Optional | unsupported | Outside planned household V1/Phase 2 implementation; future extension |
| 47 | RMD start age (73 or 75 by birth year) | Core | partial | 1951–1958/1960+ cohorts, starts strictly after RBD; 1959 final-rule status unverified |
| 48 | Uniform Lifetime Table divisors | Core | implemented | Uniform table ages 72–120+ |
| 49 | Joint & Last Survivor table (spouse >10 yrs younger) | Optional | unsupported | Outside planned household V1/Phase 2 implementation; future extension |
| 50 | Single Life Table (beneficiary annual RMDs in the window) | Core | implemented | Single Life table and annual decrement |
| 51 | Death before vs. after Required Beginning Date flag | Core | partial | After-RBD enforced; before-RBD cases deferred |
| 52 | Spousal rollover / treat-as-own election | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 53 | Inherited Roth IRA rules (10-year, no annual RMDs) | Core | implemented | Qualified Roth distributed at year ten, no annual RMDs |
| 54 | Roth 5-year rules and age 59½ | Optional | partial | Require qualified five-year clock; early-access cases unsupported |
| 55 | No recharacterization of conversions | Phase 2 | implemented | Irreversible nonnegative conversions |
| 56 | RMD must be taken before converting in RMD years | Core | implemented | RMD separate from conversion, paid before conversion |
| 57 | Missed RMD excise tax | Optional | partial | Hard annual RMD feasibility; no penalty computation |
| 58 | Federal basic exclusion amount (indexed) and future path | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 59 | Federal estate / gift tax rate (top 40%) | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 60 | Annual gift tax exclusion per donee (indexed) | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 61 | Gift-splitting with spouse; number of donees (incl. spouses/grandkids) | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 62 | Adjusted taxable gifts / lifetime exemption used | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 63 | Portability (DSUE) election | Phase 2 | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 64 | IRD §691(c) deduction for heirs | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 65 | Step-up in basis at death on taxable assets | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 66 | Tax-exclusive vs. tax-inclusive nature of gift vs. estate tax | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 67 | Gifts within 3 years of death add-back (gift tax paid) | Optional | unsupported | Outside planned household V1/Phase 2 implementation; future extension |
| 68 | Expected return by account / asset mix | Core | partial | Deterministic annual account-specific returns |
| 69 | Return volatility / correlation; sequence risk | Phase 2 | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 70 | Inflation | Core | partial | Bracket indexing only; spending/exemptions deferred |
| 71 | Asset location across Trad / Roth / Taxable | Phase 2 | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 72 | Taxable account tax drag (yield, turnover, QDI share) | Core | partial | Exogenous net taxable return, no yield/turnover model |
| 73 | Advisory / fund fees by account | Optional | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 74 | Discount rate for PV comparisons | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 75 | Annual Roth conversion amount (owner, then surviving spouse) | Core | partial | Annual owner conversions optimized; survivor deferred |
| 76 | Annual IRA distribution earmarked for gifting | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 77 | Hold / take RMD only | Core | implemented | RMD-only owner benchmark |
| 78 | Source used to pay conversion / distribution tax | Core | partial | Explicit cash budget and IRA cash withdrawals; no sale/basis model |
| 79 | Withdrawal sequencing for spending (taxable / trad / Roth order) | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 80 | Heir's withdrawal schedule within the 10-year window | Core | implemented | Ten annual withdrawals jointly optimized with conversions |
| 81 | Combinations / hybrid pathways | Core | partial | Convert/hold/retained cash withdrawal mix; lifetime gifts deferred |
| 82 | Conversion target constraints (bracket cap, IRMAA cap, buffer) | Core | partial | Bracket-fill heuristic and fixed-schedule optimizer constraints; no IRMAA cap |
| 83 | Total household + heir taxes paid (PV) | Core | partial | Nominal ordinary taxes only; PV, IRMAA/state/estate deferred |
| 84 | Heirs' after-tax terminal wealth (common date) | Core | partial | Common-date wealth in V1 scope; gifting/estate omitted |
| 85 | Owner after-tax lifetime spending sufficiency | Core | deferred | No spending model; other income assumed consumed after baseline tax |
| 86 | Pathway ranking and margin of victory | Core | partial | V1 strategy ranking only; household segmentation deferred |
| 87 | Break-even heir bracket / break-even age gap | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 88 | Estate tax paid (federal + state) by pathway | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 89 | IRMAA cost by pathway | Core | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
| 90 | Effective marginal rate on each conversion / distribution dollar | Phase 2 | deferred | Deferred beyond V1; see workbook treatment and Phase 2 roadmap |
