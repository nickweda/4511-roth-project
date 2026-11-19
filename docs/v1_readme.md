> Historical V1 documentation. Superseded by employer V2; no longer the active roadmap.

# Roth conversion and inherited IRA optimizer — V1

A working deterministic Python optimizer maximizing one adult heir's **after-tax wealth on December 31 of death year + 10**. It jointly chooses annual owner Roth conversions, owner cash IRA withdrawals, and inherited traditional IRA withdrawals, with progressive federal ordinary income tax, owner/inherited RMDs, explicit tax funding, and year-ten liquidation.

This is the requested small V1. Lifetime gifting, spouse-first inheritance, estate/state taxes, Social Security, IRMAA and spending are deferred. **V1 does not fulfill all 67 workbook Core requirements**, and does not yet provide the full three-pathway gift/convert/hold comparison.

## Install and run

Python 3.11 or newer, from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
python scripts/build_registry.py
python -m pytest -q
python scripts/run_example.py
```

Optional: install exact tested dependencies with `python -m pip install -r requirements-lock.txt` before the editable installation. The lock records this environment; other Python/platform combinations may need different versions.

Change `config/example.json`, or use `python scripts/run_example.py --scenario config/your_household.json --output results/your_run`. Place `tax_2026.json` and `rmd_tables.json` beside custom scenarios, or adjust `tax_file` relative to the scenario directory. Income and return fields accept scalars or annual lists: owner income has one value per owner year, heir income ten values, and each return list spans all owner years plus ten heir years. `bracket_indexing` is a constant annual projection assumption from the tax table year. Lower/similar/higher heir incomes can be evaluated by changing `heir_income`; `scripts/run_sensitivity.py` supplies three illustrative cases.

## Workbook and architecture

The unchanged source workbook has 90 variables: 67 Core, 12 Phase 2, 11 Optional. `data/variable_registry.json` and `.csv` preserve original IDs and all twelve original columns, including names, symbols, types, priorities and treatments. The JSON includes a source checksum. Only a subset are decisions.

Read [the formulation and architecture](docs/model.md), [verified IRS sources and assumptions](docs/sources.md), and [all 90 variable coverage entries](docs/gap_analysis.md) ([CSV](docs/gap_analysis.csv)). Coverage is currently 12 implemented, 28 partial, 44 deferred, and 6 unsupported; “partial” explicitly does not claim full workbook-row compliance.

## Example and interpretation

The example starts in 2030: single owner age 74, $1.5M pretax IRA, $150K qualified Roth, $250K taxable cash, $60K annual ordinary income; adult heir earns $180K annually. Owner dies December 31, 2034 **after** the year's RMD and conversion. Inherited years are 2035–2044. Assumed annual returns are 5% for traditional/Roth and 3.5% net for taxable cash. Published 2026 federal tables are frozen as an explicit future-tax assumption.

| Strategy | After-tax wealth, end of 2044 |
|---|---:|
| Jointly optimized | $3,054,394 |
| Equal conversion target | $3,036,074 |
| Current-bracket fill | $2,822,509 |
| No conversion; optimized heir withdrawals | $2,775,409 |
| No conversion; RMDs then final distribution | $2,766,493 |
| No conversion; level-fraction heir withdrawals | $2,733,338 |

The optimized schedule converts about $1.387M over five years, starting with about $540K in 2030. Early tax-free compounding can justify a higher owner bracket under these assumptions. Cash taxes are explicitly funded: owner incremental taxes total about $437K, and the taxable cash account reaches approximately zero at death. The heir takes early RMDs and later withdrawals near $37,875 to use the remaining 24% bracket space. Heir incremental tax totals about $51K. Relative to the RMD-then-final no-conversion baseline, terminal wealth rises about $287,900 (10.4%). These are scenario-specific model results; omitted costs and spending needs can materially change the strategy.

All strategies use identical simulation/tax code and the same terminal date. Baseline income is assumed consumed after its own tax; only incremental tax on modeled IRA flows reduces tracked wealth. Annual files show baseline, incremental, and total ordinary income taxes separately. Taxable returns are already net of investment taxes; those embedded taxes are not separately totaled. Lower nominal tax totals alone do not imply higher terminal wealth.

Outputs in `results/` include annual decisions and balances for every strategy, `comparison.csv`, `comparison.png`, `solver_diagnostics.json`, and `run_inputs.json`. The chart shows the optimized schedule, balances, and strategy comparison. Tax funding is limited to modeled cash and IRA withdrawals; no silent outside assets or borrowing. No spending reserve is imposed.

## Validation and limits

The solver is SciPy HiGHS linear programming with exact progressive-tax epigraphs. Each solution is independently replayed, checked for account/RMD feasibility, and reconciled to the LP objective. Tests cover published brackets, an independently solved flat-tax identity, a small conversion/withdrawal enumeration, tax funding without starting cash, death-year timing, and infeasible/unsupported configurations. See solver diagnostics for numerical residuals.

Supported scenarios are deliberately guarded: single owner and single non-EDB adult heir, birth cohorts 1951–1958 or 1960 onward, start strictly after the owner's cohort RMD age, start year 2029 or later, already qualified Roth, fully pretax IRA, no modeled estate exposure. Estate/gift taxes are omitted rather than calculated as zero under a verified exemption test. Future brackets are assumptions. Taxable securities basis and gain realization are absent. Roth distributions are fixed to year ten; a different return ordering could favor earlier Roth distributions. The terminal horizon is fixed to death + ten years. Deterministic perfect foresight is assumed. The Phase 2 roadmap is in `docs/model.md`.

## V1 audit

The [V1 audit report](docs/v1_audit.md) records corrected defects, scope limits and numerical evidence. The expanded suite has 78 passing tests. Reproduce the independent 15-scenario / 75-ledger checks with:

```bash
python -m pytest -q --junitxml=results/audit/tests.xml
python scripts/validate_v1.py
```

Post-solve acceptance now includes fixed/nonnegative bounds, tax-epigraph tightness, primal/dual gap, stationarity and complementary slackness, as well as full simulator replay. Before-RBD scenarios remain explicitly unsupported. No V2 financial features were introduced.
