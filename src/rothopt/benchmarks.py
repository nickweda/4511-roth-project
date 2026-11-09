"""Reproducible heuristics, with all results evaluated by the same simulator."""
import numpy as np
from scipy.optimize import brentq
from .model import simulate, owner_divisor, inherited_divisor
from .tax import incremental_tax, bracket_room


def benchmark(s, tax, rules, policy='no_conversion', inherited='rmd_then_final'):
    if policy not in ('no_conversion', 'bracket_fill', 'equal_conversion'):
        raise ValueError('Unknown conversion policy')
    if inherited not in ('rmd_then_final', 'level_fraction'):
        raise ValueError('Unknown inherited policy')
    s.validate(tax, rules)
    T, C = s.traditional, s.taxable_cash
    conversions, withdrawals = [], []
    for i in range(s.owner_years):
        year = s.start_year+i
        age = year-s.owner_birth_year
        base = s.value('owner_income', i)
        rmd = T / owner_divisor(s, rules, i)
        available = T*(1+s.value('ira_return', i))
        cash = C*(1+s.value('cash_return_net', i))
        # Cash plus after-tax RMD funds conversion tax. Heuristics do not add voluntary withdrawals.
        def funded(c):
            return cash + rmd - incremental_tax(base, rmd+c, tax, s.owner_status, age, year, s.bracket_indexing)
        if funded(0) < -1e-7:
            raise ValueError('RMD cannot be funded in this return scenario')
        cap = max(0, available-rmd)
        if funded(cap) < 0:
            cap = brentq(funded, 0, cap)
        target = 0 if policy == 'no_conversion' else s.traditional/s.owner_years if policy == 'equal_conversion' else bracket_room(base+rmd, tax, s.owner_status, age, year, s.bracket_indexing)
        c = min(cap, target)
        conversions.append(c); withdrawals.append(rmd)
        T = available-rmd-c
        C = funded(c)
    heir = []
    for k in range(1,11):
        i = s.owner_years+k-1
        available = T*(1+s.value('ira_return', i))
        rmd = T/inherited_divisor(s, rules, k)
        d = available if k == 10 else rmd if inherited == 'rmd_then_final' else max(rmd, available/(11-k))
        if d > available+0.02:
            raise ValueError('RMD exceeds available assets after severe loss')
        heir.append(d); T = available-d
    return simulate(s, tax, rules, conversions, withdrawals, heir)
