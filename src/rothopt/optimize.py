"""Exact linear programming formulation for V1's convex piecewise linear taxes."""
from dataclasses import dataclass
import numpy as np
from scipy.optimize import linprog
from .model import simulate, terminal_wealth, tax_context, owner_divisor, inherited_divisor
from .tax import income_tax, tax_lines


@dataclass
class Solution:
    annual: object
    diagnostics: dict

    @property
    def wealth(self):
        return terminal_wealth(self.annual)


def optimize(s, tax, rules, fixed_conversions=None, fixed_owner_withdrawals=None, fixed_heir_withdrawals=None,
             *, method='highs', presolve=True):
    s.validate(tax, rules)
    if method not in ('highs', 'highs-ds', 'highs-ipm'):
        raise ValueError('Use highs, highs-ds, or highs-ipm')
    n, h = s.owner_years, len(s.years)
    # Affine vectors: first m entries are coefficients, final entry is constant.
    m = 2*n + 10 + h
    def constant(x):
        a = np.zeros(m+1); a[-1] = x
        return a
    def variable(j):
        a = constant(0); a[j] = 1
        return a
    T, R, C = map(constant, (s.traditional, s.roth, s.taxable_cash))
    inequalities, equalities = [], []
    bounds = [(0, None)] * m
    for values, offset, count in ((fixed_conversions, 0, n), (fixed_owner_withdrawals, n, n), (fixed_heir_withdrawals, 2*n, 10)):
        if values is not None:
            if np.asarray(values).shape != (count,) or not np.all(np.isfinite(values)) or np.min(values) < 0:
                raise ValueError('Invalid fixed schedule')
            for j, v in enumerate(values):
                bounds[offset+j] = (float(v), float(v))
    for i, year in enumerate(s.years):
        owner = i < n
        c = variable(i) if owner else constant(0)
        d = variable(n+i) if owner else variable(2*n+i-n)
        z = variable(2*n+10+i)
        # In year ten the terminal equality requires full post-growth liquidation.
        # Do not also impose a life-expectancy withdrawal exceeding the entire account after a loss.
        if i < h-1:
            minimum = T / (owner_divisor(s, rules, i) if owner else inherited_divisor(s, rules, i-n+1))
            inequalities.append(minimum-d)
        base, status, age, _ = tax_context(s, i)
        base_tax = income_tax(base, tax, status, age, year, s.bracket_indexing)
        for slope, intercept in tax_lines(tax, status, age, year, s.bracket_indexing):
            inequalities.append(slope*(c+d) + constant(slope*base+intercept-base_tax) - z)
        T = T*(1+s.value('ira_return', i)) - c - d
        R = R*(1+s.value('roth_return', i)) + c
        C = C*(1+s.value('cash_return_net', i)) + d - z
        inequalities.extend([-T, -C])
    equalities.append(T)
    objective = -(C+R)
    A = np.array(inequalities); E = np.array(equalities)
    if not all(np.all(np.isfinite(v)) for v in (objective, A, E)):
        raise ValueError('Nonfinite optimization coefficients; check return/indexing horizon')
    # Solve in monetary units that keep initial balances at most one million units.
    # Coefficients and tax slopes are unchanged; RHS, bounds and solver objective use these units.
    scale = max(1.0, s.traditional/1e6, s.roth/1e6, s.taxable_cash/1e6)
    scaled_bounds = [(lo/scale, None if hi is None else hi/scale) for lo,hi in bounds]
    result = linprog(objective[:-1], A_ub=A[:,:-1], b_ub=-A[:,-1]/scale,
                     A_eq=E[:,:-1], b_eq=-E[:,-1]/scale, bounds=scaled_bounds, method=method,
                     options={'presolve': presolve, 'primal_feasibility_tolerance': 1e-9,
                              'dual_feasibility_tolerance': 1e-9, 'ipm_optimality_tolerance': 1e-10})
    if not result.success:
        raise RuntimeError(f'Optimization failed: {result.message}')
    x = result.x * scale
    if not np.all(np.isfinite(x)) or not np.isfinite(result.fun):
        raise RuntimeError('Nonfinite solver result')
    lower = np.array([lo for lo,hi in bounds])
    upper = np.array([np.inf if hi is None else hi for lo,hi in bounds])
    bound_residual = max(0.0, float(np.max(lower-x)), float(np.max(x-upper)))
    residual = max(bound_residual, float(np.max(A[:,:-1]@x + A[:,-1])), float(np.max(np.abs(E[:,:-1]@x+E[:,-1]))))
    if residual > 0.02:
        raise RuntimeError(f'Constraint residual ${residual}')
    # Recompute taxes and every account independently; never report LP tax epigraphs as actual taxes.
    annual = simulate(s, tax, rules, x[:n], x[n:2*n], x[2*n:2*n+10])
    lp_wealth = float(-result.fun * scale - objective[-1])
    discrepancy = abs(terminal_wealth(annual) - lp_wealth)
    if discrepancy > 0.05:
        raise RuntimeError(f'LP/simulator wealth mismatch ${discrepancy}')
    # Independently verify the dual certificate and complementary slackness, including fixed bounds.
    y, v = result.ineqlin.marginals, result.eqlin.marginals
    lm, um = result.lower.marginals, result.upper.marginals
    finite_upper = np.isfinite(upper)
    dual_objective = float(-A[:,-1]@y - E[:,-1]@v + lower@lm + upper[finite_upper]@um[finite_upper])
    gap = abs(float(result.fun*scale) - dual_objective)
    stationarity = float(np.max(np.abs(objective[:-1] - A[:,:-1].T@y - E[:,:-1].T@v - lm - um)))
    dual_sign = max(0.0, float(np.max(y)), float(np.max(-lm)), float(np.max(um)))
    complementarity = max(float(np.max(np.abs(y*(-A[:,-1]-A[:,:-1]@x)))),
                          float(np.max(np.abs(lm*(x-lower)))),
                          float(np.max(np.abs(um[finite_upper]*(upper[finite_upper]-x[finite_upper])))) if np.any(finite_upper) else 0.0)
    if not np.all(np.isfinite([gap, stationarity, dual_sign, complementarity])) or gap > 0.05 or complementarity > 0.05 or max(stationarity, dual_sign) > 1e-7:
        raise RuntimeError(f'Optimality certificate failed: gap=${gap}, complementarity=${complementarity}, stationarity={stationarity}')
    tax_slack = float(np.max(np.abs(x[2*n+10:] - annual.incremental_tax.to_numpy())))
    if tax_slack > 0.02:
        raise RuntimeError(f'Tax epigraph is not tight: ${tax_slack}')
    return Solution(annual, dict(solver=f'scipy.optimize.linprog / {method}', presolve=bool(presolve), success=True,
                                message=result.message, iterations=int(result.nit),
                                dollar_scale=scale, max_bound_violation_dollars=bound_residual,
                                max_constraint_violation_dollars=residual,
                                primal_dual_gap_dollars=gap, stationarity_residual=stationarity,
                                dual_sign_violation=dual_sign, complementarity_residual_dollars=complementarity,
                                max_tax_epigraph_slack_dollars=tax_slack,
                                simulation_objective_difference_dollars=discrepancy,
                                lp_terminal_wealth=lp_wealth))
