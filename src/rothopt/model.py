"""Historical V1 simulator; employer V2 uses :mod:`rothopt.engine_v2`.

Kept for reproducible V1 results and solver regression tests. Its single-owner
restrictions are not the active V2 scope. See docs/v2_gap_analysis.md.
"""
from dataclasses import dataclass
from pathlib import Path
import json
import numpy as np
import pandas as pd
from .tax import income_tax, incremental_tax


@dataclass
class Scenario:
    start_year: int
    death_year: int
    owner_birth_year: int
    heir_birth_year: int
    owner_status: str
    heir_status: str
    traditional: float
    roth: float
    taxable_cash: float
    first_roth_year: int
    owner_income: float | list
    heir_income: float | list
    ira_return: float | list
    roth_return: float | list
    cash_return_net: float | list
    bracket_indexing: float = 0.0
    description: str = ''

    @property
    def owner_years(self):
        return self.death_year - self.start_year + 1

    @property
    def years(self):
        return list(range(self.start_year, self.death_year + 11))

    def value(self, field, i):
        x = getattr(self, field)
        return float(x[i] if isinstance(x, list) else x)

    def validate(self, tax, rules):
        for field in ('start_year', 'death_year', 'owner_birth_year', 'heir_birth_year', 'first_roth_year'):
            if isinstance(getattr(self, field), bool) or not isinstance(getattr(self, field), (int, np.integer)):
                raise ValueError(f'{field} must be an integer calendar year')
        rates = np.asarray(tax['rates'], dtype=float)
        if rates.ndim != 1 or len(rates) == 0 or not np.all(np.isfinite(rates)) or np.any(rates < 0) or np.any(rates >= 1) or np.any(np.diff(rates) < 0):
            raise ValueError('LP requires finite nondecreasing tax rates in [0, 1)')
        for p in tax['statuses'].values():
            thresholds = np.asarray(p['thresholds'], dtype=float)
            if len(thresholds) != len(rates)-1 or not np.all(np.isfinite(thresholds)) or np.any(thresholds <= 0) or np.any(np.diff(thresholds) <= 0):
                raise ValueError('Invalid tax bracket thresholds')
            if any(not np.isfinite(p[k]) or p[k] < 0 for k in ('standard_deduction', 'aged_additional')):
                raise ValueError('Invalid tax deduction')
        if self.start_year < 2029 or self.death_year < self.start_year:
            raise ValueError('V1 supports start >= 2029 and death >= start; senior phaseout not implemented')
        age = self.start_year - self.owner_birth_year
        # V1 deliberately starts after RBD; avoid first-RMD April deferral/cohort edge cases.
        cohort = next((x for x in rules['rmd_start_cohorts'] if x['birth_min'] <= self.owner_birth_year <= x['birth_max']), None)
        if cohort is not None and not cohort['verified']:
            raise ValueError('RMD cohort parameter is unverified; update the rules file after verification')
        rmd_age = cohort['age'] if cohort else None
        if rmd_age is None or age <= rmd_age:
            raise ValueError('V1 requires birth >= 1951 and start age strictly above cohort RMD age')
        if self.start_year - self.heir_birth_year < 18 or self.heir_birth_year - self.owner_birth_year <= 10:
            raise ValueError('V1 requires adult heir more than ten years younger, assumed non-disabled/non-EDB')
        if self.first_roth_year > self.start_year - 5:
            raise ValueError('V1 requires an already qualified Roth five-year clock')
        for x in (self.traditional, self.roth, self.taxable_cash):
            if not np.isfinite(x) or x < 0:
                raise ValueError('Starting balances must be finite and nonnegative')
        if not np.isfinite(self.bracket_indexing) or self.bracket_indexing <= -1:
            raise ValueError('Invalid bracket indexing')
        for field in ('owner_income', 'heir_income', 'ira_return', 'roth_return', 'cash_return_net'):
            x = getattr(self, field)
            length = self.owner_years if field == 'owner_income' else 10 if field == 'heir_income' else len(self.years)
            if isinstance(x, list) and len(x) != length:
                raise ValueError(f'{field} must contain {length} values')
            values = x if isinstance(x, list) else [x]
            if any(not np.isfinite(v) or v < (0 if 'income' in field else -0.999999) for v in values):
                raise ValueError(f'Invalid {field}')
        for status in (self.owner_status, self.heir_status):
            if status != 'single':
                raise ValueError('V1 supports single filing only; spouse household is deferred')
            if status not in tax['statuses']:
                raise ValueError('Missing tax status')
        for i in range(self.owner_years):
            owner_divisor(self, rules, i)
        inherited_divisor(self, rules, 1)


def load_scenario(path):
    path = Path(path)
    data = json.loads(path.read_text())
    tax = json.loads((path.parent / data.pop('tax_file')).read_text())
    s = Scenario(**data)
    rules = json.loads((path.parent / 'rmd_tables.json').read_text())
    s.validate(tax, rules)
    return s, tax, rules


def owner_divisor(s, rules, i):
    age = s.start_year + i - s.owner_birth_year
    return checked_divisor(rules['uniform'], min(age, 120))


def checked_divisor(table, age):
    value = table.get(str(age))
    if value is None or not np.isscalar(value) or not np.isfinite(value) or value < 1:
        raise ValueError(f'Invalid or missing RMD divisor for age {age}')
    return float(value)


def inherited_divisor(s, rules, k):
    single = rules['single']
    heir_age = s.death_year + 1 - s.heir_birth_year
    owner_age = s.death_year - s.owner_birth_year
    initial = max(checked_divisor(single, min(heir_age, 120)), checked_divisor(single, min(owner_age, 120)) - 1)
    return max(1.0, initial - (k - 1))


def tax_context(s, i):
    owner = i < s.owner_years
    year = s.years[i]
    age = year - (s.owner_birth_year if owner else s.heir_birth_year)
    base = s.value('owner_income' if owner else 'heir_income', i if owner else i - s.owner_years)
    return base, s.owner_status if owner else s.heir_status, age, year


def simulate(s, tax, rules, conversions, owner_withdrawals, heir_withdrawals, tolerance=0.02):
    s.validate(tax, rules)
    if not np.isfinite(tolerance) or tolerance < 0 or tolerance > 0.02:
        raise ValueError('Feasibility tolerance must be between zero and $0.02')
    c, d, w = [np.asarray(x, dtype=float) for x in (conversions, owner_withdrawals, heir_withdrawals)]
    if c.shape != (s.owner_years,) or d.shape != c.shape or w.shape != (10,):
        raise ValueError('Wrong schedule lengths')
    if any(not np.all(np.isfinite(x)) or np.min(x) < -tolerance for x in (c, d, w)):
        raise ValueError('Nonfinite or negative decision')
    T, R, C = s.traditional, s.roth, s.taxable_cash
    rows = []
    for i, year in enumerate(s.years):
        owner = i < s.owner_years
        cv, wd = (max(c[i], 0), max(d[i], 0)) if owner else (0.0, max(w[i-s.owner_years], 0))
        minimum = T / (owner_divisor(s, rules, i) if owner else inherited_divisor(s, rules, i-s.owner_years+1))
        if not owner and i == len(s.years)-1:
            minimum = T * (1 + s.value('ira_return', i))
        available = T * (1 + s.value('ira_return', i))
        if wd < minimum - tolerance or wd + cv > available + tolerance:
            raise ValueError(f'IRA availability/RMD violation in {year}')
        base, status, age, _ = tax_context(s, i)
        inc = incremental_tax(base, cv + wd, tax, status, age, year, s.bracket_indexing)
        base_tax = income_tax(base, tax, status, age, year, s.bracket_indexing)
        opening = T
        T = available - cv - wd
        R = R * (1 + s.value('roth_return', i)) + cv
        C = C * (1 + s.value('cash_return_net', i)) + wd - inc
        roth_distribution = R if i == len(s.years)-1 else 0.0
        R -= roth_distribution
        C += roth_distribution
        if not np.all(np.isfinite([T, R, C, inc, base_tax, minimum])):
            raise ValueError(f'Nonfinite account or tax calculation in {year}')
        if min(T, R, C) < -tolerance:
            raise ValueError(f'Negative funded balance in {year}')
        rows.append(dict(year=year, phase='owner' if owner else 'heir', opening_traditional=opening,
                         conversion=cv, owner_withdrawal=wd if owner else 0,
                         heir_withdrawal=0 if owner else wd, required_distribution=minimum,
                         incremental_tax=inc, baseline_income_tax=base_tax, total_income_tax=base_tax+inc,
                         traditional=T, roth=R, taxable_cash=C, roth_distribution=roth_distribution))
    if abs(T) > tolerance:
        raise ValueError('Inherited traditional IRA not emptied by year ten')
    frame = pd.DataFrame(rows)
    frame.attrs['terminal_year'] = s.death_year + 10
    return frame


def terminal_wealth(frame):
    """Wealth only after terminal traditional liquidation; reject incomplete ledgers."""
    if frame.empty:
        raise ValueError('Empty terminal wealth ledger')
    last = frame.iloc[-1]
    owner_rows = frame[frame.phase == 'owner']
    if owner_rows.empty:
        raise ValueError('Missing owner history for terminal evaluation date')
    death_year = int(owner_rows.year.max())
    expected_years = list(range(int(frame.year.iloc[0]), death_year + 11))
    if (frame.year.tolist() != expected_years or last['phase'] != 'heir'
            or last['year'] != death_year + 10
            or last['year'] != frame.attrs.get('terminal_year', death_year + 10)):
        raise ValueError('Ledger does not end at its terminal evaluation date')
    assets = np.asarray(last[['traditional', 'taxable_cash', 'roth']], dtype=float)
    if not np.all(np.isfinite(assets)):
        raise ValueError('Terminal assets must be finite')
    if abs(assets[0]) > 0.02:
        raise ValueError('Terminal traditional IRA must be fully distributed')
    if np.min(assets) < -0.02:
        raise ValueError('Negative terminal assets')
    return float(assets[1] + assets[2])
