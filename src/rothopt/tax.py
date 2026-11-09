"""Ordinary federal tax only; parameters are external to the engine."""
import numpy as np


def tax_lines(params, status, age, year, indexing=0.0):
    """Supporting affine lines (slope, intercept) in gross ordinary income."""
    p = params['statuses'][status]
    if not np.isfinite(indexing) or indexing <= -1:
        raise ValueError('Invalid bracket indexing')
    with np.errstate(over='ignore', under='ignore', invalid='ignore'):
        factor = np.power(1.0 + indexing, year - params['tax_year'])
    if not np.isfinite(factor) or factor <= 0:
        raise ValueError('Nonfinite or underflowed tax projection')
    thresholds = np.array([0, *p['thresholds']], dtype=float) * factor
    deduction = (p['standard_deduction'] + (p['aged_additional'] if age >= 65 else 0)) * factor
    rates = params['rates']
    lines, cumulative = [(0.0, 0.0)], 0.0
    for j, rate in enumerate(rates):
        if j:
            cumulative += rates[j-1] * (thresholds[j] - thresholds[j-1])
        lines.append((rate, cumulative - rate * (thresholds[j] + deduction)))
    if not np.all(np.isfinite(lines)):
        raise ValueError('Nonfinite projected tax parameters')
    return lines


def income_tax(gross, params, status='single', age=40, year=None, indexing=0.0):
    if not np.isfinite(gross) or gross < 0:
        raise ValueError('Gross ordinary income must be finite and nonnegative')
    year = params['tax_year'] if year is None else year
    return max(a * gross + b for a, b in tax_lines(params, status, age, year, indexing))


def incremental_tax(base, extra, params, status, age, year, indexing=0.0):
    if extra < -1e-6:
        raise ValueError('Negative taxable distribution')
    return income_tax(base + max(extra, 0), params, status, age, year, indexing) - income_tax(base, params, status, age, year, indexing)


def bracket_room(gross, params, status, age, year, indexing=0.0):
    p = params['statuses'][status]
    factor = (1 + indexing) ** (year - params['tax_year'])
    deduction = (p['standard_deduction'] + (p['aged_additional'] if age >= 65 else 0)) * factor
    taxable = max(0, gross - deduction)
    # At a boundary use the bracket immediately above it; top bracket has no cap.
    upper = next((x * factor for x in p['thresholds'] if x * factor > taxable + 1e-8), float('inf'))
    return max(0, upper + deduction - gross)
