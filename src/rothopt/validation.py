"""Audit reference calculations; independent of production tax/RMD/transition helpers."""
import numpy as np


def sliced_income_tax(gross, params, status, age, year, indexing):
    """Bracket-slicing reference rather than the solver's maximum-of-lines tax."""
    p = params['statuses'][status]
    factor = (1+indexing)**(year-params['tax_year'])
    taxable = max(0, gross-factor*(p['standard_deduction']+(p['aged_additional'] if age >=65 else 0)))
    total, lower = 0.0, 0.0
    for rate,upper in zip(params['rates'], [x*factor for x in p['thresholds']]+[float('inf')]):
        total += rate*max(0,min(taxable,upper)-lower)
        lower = upper
    return total


def audit_ledger(s, tax, rules, frame, tolerance=.02):
    """Reconcile all years against independent tax slicing and wealth conservation.

    Input tables are shared specifications. No production tax, RMD, simulation,
    or objective helpers are used. Returns numeric evidence or raises ValueError.
    """
    if frame.year.tolist() != list(range(s.start_year,s.death_year+11)):
        raise ValueError('Incorrect ledger calendar / terminal date')
    T,R,C = s.traditional,s.roth,s.taxable_cash
    max_error, max_tax_error, max_conservation, max_violation = 0.0,0.0,0.0,0.0
    def annual(field,index):
        value=getattr(s,field)
        return value[index] if isinstance(value,list) else value
    initial_life = max(rules['single'][str(min(s.death_year+1-s.heir_birth_year,120))],
                       rules['single'][str(min(s.death_year-s.owner_birth_year,120))]-1)
    for i,row in enumerate(frame.itertuples(index=False)):
        owner=row.year <= s.death_year
        k=row.year-s.death_year
        if row.phase != ('owner' if owner else 'heir'):
            raise ValueError('Incorrect owner/heir phase')
        conv, wd = row.conversion, row.owner_withdrawal+row.heir_withdrawal
        if (owner and abs(row.heir_withdrawal)>tolerance) or (not owner and max(abs(row.owner_withdrawal),abs(conv))>tolerance):
            raise ValueError('Flow booked to wrong taxpayer')
        base = annual('owner_income' if owner else 'heir_income',i if owner else k-1)
        age=row.year-(s.owner_birth_year if owner else s.heir_birth_year)
        status=s.owner_status if owner else s.heir_status
        base_tax=sliced_income_tax(base,tax,status,age,row.year,s.bracket_indexing)
        increment=sliced_income_tax(base+conv+wd,tax,status,age,row.year,s.bracket_indexing)-base_tax
        grownT=T*(1+annual('ira_return',i))
        grownR=R*(1+annual('roth_return',i))
        grownC=C*(1+annual('cash_return_net',i))
        minimum = T/rules['uniform'][str(min(age,120))] if owner else T/max(1,initial_life-(k-1))
        if k==10:
            minimum=grownT
        newT=grownT-conv-wd
        newR=grownR+conv
        newC=grownC+wd-increment
        roth_paid=newR if k==10 else 0
        newR-=roth_paid; newC+=roth_paid
        errors=[abs(row.opening_traditional-T),abs(row.required_distribution-minimum),
                abs(row.traditional-newT),abs(row.roth-newR),abs(row.taxable_cash-newC),
                abs(row.roth_distribution-roth_paid)]
        tax_errors=[abs(row.incremental_tax-increment),abs(row.baseline_income_tax-base_tax),
                    abs(row.total_income_tax-base_tax-increment)]
        # Internal transfers cancel; only investment growth and incremental tax change total wealth.
        conservation=abs(row.traditional+row.roth+row.taxable_cash-(grownT+grownR+grownC-increment))
        violation=max(0,-conv,-row.owner_withdrawal,-row.heir_withdrawal,-newT,-newR,-newC,minimum-wd,conv+wd-grownT)
        if not np.all(np.isfinite(errors+tax_errors+[conservation,violation])):
            raise ValueError('Nonfinite audited ledger')
        max_error=max(max_error,*errors)
        max_tax_error=max(max_tax_error,*tax_errors)
        max_conservation=max(max_conservation,conservation)
        max_violation=max(max_violation,violation)
        T,R,C=newT,newR,newC
    max_violation=max(max_violation,abs(T),abs(R))
    if max(max_error,max_tax_error,max_conservation,max_violation)>tolerance:
        raise ValueError(f'Independent ledger audit failed: balance={max_error}, tax={max_tax_error}, conservation={max_conservation}, feasibility={max_violation}')
    return dict(terminal_year=s.death_year+10,reference_terminal_wealth=float(C+R),
                max_balance_error_dollars=float(max_error),max_tax_error_dollars=float(max_tax_error),
                max_conservation_error_dollars=float(max_conservation),max_feasibility_violation_dollars=float(max_violation))
