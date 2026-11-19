"""Reproducible broader search of A's annual conversions and heir withdrawals.

Seeded optimization randomizes candidate schedules only; returns and death ages
are deterministic. Results are lower bounds on the best feasible terminal wealth,
not global optimality certificates.
"""
from dataclasses import replace,asdict
import numpy as np
from scipy.optimize import differential_evolution
from .engine_v2 import simulate, Policy, FundingError, compare


def broaden(h, heirs, seed=4511, generations=24, _strict_hold_only=False):
    best,candidates,failures=compare(h,heirs,refine=True)
    original={s:r for s,r in best.items()}
    log=[]
    evaluations=0
    infeasible=0
    def evaluate(policy):
        nonlocal evaluations,infeasible
        evaluations+=1
        try:return simulate(h,heirs,policy,keep_ledger=False).real
        except FundingError:
            infeasible+=1
            return -1e20
    def choose(strategy,policies,stage):
        nonlocal best
        before=best[strategy].real
        selected=None
        for p in policies:
            value=evaluate(p)
            if value>best[strategy].real+.001:
                best[strategy]=simulate(h,heirs,p)
                selected=p
        log.append(dict(strategy=strategy,stage=stage,before=before,after=best[strategy].real))
    def withdrawals(strategy):
        current=best[strategy]
        vectors=[tuple([a]*9) for a in (0.,.025,.05,.1,.15,.2,.3,.5,.75,1.)]
        vectors += [tuple(1/(10-k) for k in range(9))]
        for date in (2,4,6,8):
            vectors.append(tuple(float(k==date) for k in range(9)))
        choose(strategy,[replace(current.policy,withdrawal_fractions=v) for v in vectors],'withdrawal grid')
        base=best[strategy].policy
        default=base.withdrawal_fractions or ((tuple(1/(10-k) for k in range(9))) if base.pattern=='even' else (0.,)*9)
        result=differential_evolution(lambda x:-evaluate(replace(base,withdrawal_fractions=tuple(x))),
            [(0.,1.)]*9,x0=np.array(default),seed=seed+len(strategy),popsize=6,
            maxiter=generations,polish=False,tol=1e-8,workers=1)
        choose(strategy,[replace(base,withdrawal_fractions=tuple(result.x))],'withdrawal differential evolution')
        # Coordinate grid includes exact familiar fractions; two ordered sweeps.
        for order in (range(9),reversed(range(9))):
            for i in order:
                current=best[strategy].policy
                fractions=list(current.withdrawal_fractions or default)
                trials=[]
                for x in sorted(set([0.,*np.linspace(.025,1,20),1/(10-i),fractions[i]])):
                    v=fractions.copy();v[i]=float(x)
                    trials.append(replace(current,withdrawal_fractions=tuple(v)))
                choose(strategy,trials,f'withdrawal coordinate {i+1}')
    withdrawals('hold')
    strict_hold=best['hold']
    candidates.append(strict_hold)
    if _strict_hold_only:
        return strict_hold,dict(seed=seed,evaluations=evaluations,stages=log)
    # Broader holding can distribute IRA cash into its own taxable portfolio,
    # with full owner tax, without converting or gifting. This checks whether
    # restricting Hold to RMD/spending distributions favors the conversion path.
    years=h.death_year-2026+1
    edges=[0,5,10,18,24,years]
    hold_base=best['hold'].policy
    hold_fracs=hold_base.withdrawal_fractions or (0.,)*9
    def hold_blocks(x):
        amounts=np.concatenate([np.repeat(v*100000,b-a) for v,a,b in zip(x[:5],edges[:-1],edges[1:])])
        return replace(hold_base,owner_distribution_amounts=tuple(amounts),withdrawal_fractions=tuple(x[5:]))
    opt=differential_evolution(lambda x:-evaluate(hold_blocks(x)),[(0.,5.)]*5+[(0.,1.)]*9,
        x0=np.array([0.]*5+list(hold_fracs)),seed=seed+100,popsize=6,maxiter=generations,
        polish=False,tol=1e-8,workers=1)
    choose('hold',[hold_blocks(opt.x)],'hold elective lifetime distributions plus heir decisions')
    for order in (range(years),reversed(range(years))):
        for i in order:
            p=best['hold'].policy
            amounts=list(p.owner_distribution_amounts or (0.,)*years)
            trials=[]
            for value in (0.,25000.,50000.,75000.,100000.,150000.,200000.,300000.,500000.,amounts[i]*.75,amounts[i]*1.25):
                v=amounts.copy();v[i]=value
                trials.append(replace(p,owner_distribution_amounts=tuple(v)))
            choose('hold',trials,f'hold elective distribution year {i+1}')
    withdrawals('hold')
    withdrawals('convert')
    # More gift sizes, retaining both capped/uncapped modes and both timing rules.
    choose('gift',[Policy('gift',capped=c,fraction=float(x),pattern=pattern)
        for c in (True,False) for pattern in ('even','rmd_lump')
        for x in (.0025,.005,.0075,.01,.015,.02,.03,.04,.06,.075,.125,.15)],'expanded gift fraction grid')
    withdrawals('gift')
    years=h.death_year-2026+1
    factors=1.025**np.arange(years)
    # Five economically distinct owner periods, including Single survivor years.
    edges=[0,5,10,18,24,years]
    old=best['convert']
    real=old.annual.conversion.iloc[:years].to_numpy()/factors
    means=[float(np.mean(real[a:b]))/100000 for a,b in zip(edges[:-1],edges[1:])]
    base=old.policy
    fractions=base.withdrawal_fractions or ((0.,)*9 if base.pattern=='rmd_lump' else tuple(1/(10-k) for k in range(9)))
    def block_policy(x):
        amounts=np.concatenate([np.repeat(value*100000,b-a) for value,a,b in zip(x[:5],edges[:-1],edges[1:])])
        return replace(base,targets=None,conversion_amounts=tuple(amounts),withdrawal_fractions=tuple(x[5:]))
    result=differential_evolution(lambda x:-evaluate(block_policy(x)),[(0.,8.)]*5+[(0.,1.)]*9,
        x0=np.array(means+list(fractions)),seed=seed,popsize=6,maxiter=generations,
        polish=False,tol=1e-8,workers=1)
    choose('convert',[block_policy(result.x)],'joint five-period conversions and nine heir decisions')
    # Full annual conversion grid refinement does not force bracket filling.
    for order in (range(years),reversed(range(years))):
        for i in order:
            current=best['convert']
            amounts=(list(current.policy.conversion_amounts) if current.policy.conversion_amounts is not None
                else list(current.annual.conversion.iloc[:years].to_numpy()/factors))
            controls=sorted(set([0.,25000.,50000.,75000.,100000.,150000.,200000.,300000.,500000.,800000.,
                                 amounts[i],amounts[i]*.75,amounts[i]*1.25]))
            trials=[]
            for x in controls:
                v=amounts.copy();v[i]=float(x)
                trials.append(replace(current.policy,targets=None,conversion_amounts=tuple(v)))
            choose('convert',trials,f'free annual conversion coordinate {i+1}')
    withdrawals('convert')
    for s,r in best.items():
        candidates.append(r)
    return best,original,candidates,dict(seed=seed,generations=generations,evaluations=evaluations,
        infeasible_evaluations=infeasible,stages=log,initial_rejected_policies=failures,
        strict_hold_real=strict_hold.real,strict_hold_policy=asdict(strict_hold.policy),
        warning='Seeded finite and local nonlinear searches; no continuous global upper bound or global optimum proof.')
