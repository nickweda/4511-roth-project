"""Replay saved Household A controls; enforce the employer's RMD-only baseline.

No new optimization or tax-law validation. Run from the repository root:
python scripts/review_household_a.py --output results/employer_review
"""
import argparse
import json
from pathlib import Path
import pandas as pd
from rothopt.scope_v2 import load_workbook_scope
from rothopt.engine_v2 import Policy, simulate
from rothopt.tax_v2 import Taxes
from rothopt.validation_v2 import validate_checkpoint
from rothopt.audit_household_a import audit

TAXES=['federal_income_tax','state_income_tax','irmaa','gift_tax',
       'federal_estate_tax','state_estate_tax','lifetime_heir_federal_tax',
       'lifetime_heir_state_tax','lifetime_heir_irmaa']


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('results/employer_review'))
    args=parser.parse_args();out=args.output;out.mkdir(parents=True,exist_ok=True)
    saved=Path('results/checkpoint1')
    inputs=json.loads((saved/'run_inputs.json').read_text())
    searches=json.loads((saved/'search_diagnostics.json').read_text())
    scope=load_workbook_scope();h=scope.households['A']
    assert inputs['sha256']==scope.sha256, 'Workbook changed since saved search'
    summary=[];channels=[];evidence={};checks={};annual=[]
    for key,heir in scope.heirs.items():
        checks[key]=validate_checkpoint(h,heir)
        assert all(c['status']=='PASS' for c in checks[key])
        controls=[Policy(**d['strict_hold_policy']) for d in searches[key]
                  if 'strict_hold_policy' in d]
        strict=max((simulate(h,heir,p,hold_rmd_only=True) for p in controls),key=lambda r:r.real)
        policies={'hold_rmd_only':strict,
                  **{s:simulate(h,heir,Policy(**p)) for s,p in inputs['policies'][key].items()}}
        zero=simulate(h,heir,tax=Taxes(mode='zero')).real
        for name,result in policies.items():
            f=result.annual;owner=f[f.phase=='owner'];last=f.iloc[-1]
            report=audit(h,heir,f);assert report['status']=='PASS'
            evidence[f'{key}_{name}']=report
            oldname='hold_rmd_spending_only' if name=='hold_rmd_only' else name
            old=pd.read_csv(saved/f'A-{key}_{oldname}_annual.csv')
            numeric=f.select_dtypes(include='number').columns
            error=float((f[numeric]-old[numeric]).abs().max().max())
            assert error<.02, f'Saved ledger mismatch: {key} {name} {error}'
            extra=float((owner.withdrawal-owner.required_distribution).sum())
            if name=='hold_rmd_only':assert abs(extra)<.01
            summary.append(dict(case='A-'+key,strategy=name,
                terminal_wealth_2026=result.real,
                margin_vs_rmd_only=result.real-strict.real,
                margin_percent=100*(result.real/strict.real-1),
                owner_extra_ira_nominal=extra,
                owner_rmd_nominal=float(owner.required_distribution.sum()),
                owner_conversions_nominal=float(owner.conversion.sum()),
                all_taxes_nominal=float(f[TAXES].sum().sum()),
                terminal_traditional=float(last.traditional),terminal_roth=float(last.roth),
                terminal_taxable=float(last.taxable+last.heir_taxable),
                terminal_ira_tax_liability=0.,saved_ledger_max_error=error,
                max_balance_residual=float(f.reconciliation_residual.abs().max()),audit=report['status']))
            f.assign(case='A-'+key,strategy=name).to_csv(out/f'A-{key}_{name}_annual.csv',index=False)
            annual.append(f.assign(case='A-'+key,strategy=name))
            factor=1.06**(h.death_year+10-f.year)/1.025**(h.death_year+10-2026+1)
            amounts={}
            for phase in ('owner','heir'):
                for field in TAXES:
                    amounts[f'{phase}_{field}']=float((f[field]*factor*(f.phase==phase)).sum())
            residual=zero-result.real-sum(amounts.values())
            assert abs(residual)<.02
            channels.append(dict(case='A-'+key,strategy=name,**amounts,
                                 zero_tax_wealth_2026=zero,total_tax_opportunity_cost=sum(amounts.values()),
                                 wealth_identity_residual=residual))
    table=pd.DataFrame(summary);cost=pd.DataFrame(channels)
    table.to_csv(out/'comparison.csv',index=False)
    cost.to_csv(out/'tax_channels.csv',index=False)
    pd.concat(annual).to_csv(out/'all_annual_ledgers.csv',index=False)
    (out/'verification.json').write_text(json.dumps(dict(employer_checks=checks,independent_audits=evidence),indent=2))
    brief=table[['case','strategy','terminal_wealth_2026','margin_vs_rmd_only','margin_percent','owner_extra_ira_nominal']]
    explanations=[]
    for key in scope.heirs:
        subset=cost[cost.case=='A-'+key].set_index('strategy').select_dtypes(include='number')
        for name in ('convert','gift','hold'):
            difference=subset.loc['hold_rmd_only']-subset.loc[name]
            owner=sum(difference['owner_'+x] for x in ('federal_income_tax','state_income_tax'))
            heir=sum(difference[p+'_'+x] for p in ('owner','heir') for x in
                     ('lifetime_heir_federal_tax','lifetime_heir_state_tax'))
            heir+=sum(difference['heir_'+x] for x in ('federal_income_tax','state_income_tax'))
            irmaa=sum(difference[p+'_'+x] for p in ('owner','heir') for x in ('irmaa','lifetime_heir_irmaa'))
            estate=sum(difference[p+'_'+x] for p in ('owner','heir') for x in ('federal_estate_tax','state_estate_tax','gift_tax'))
            expected=float(table[(table.case=='A-'+key)&(table.strategy==name)].margin_vs_rmd_only.iloc[0])
            assert abs(owner+heir+irmaa+estate-expected)<.02
            explanations.append(dict(case='A-'+key,strategy=name,owner_income_tax_effect=owner,
                heir_income_tax_effect=heir,irmaa_effect=irmaa,estate_and_gift_tax_effect=estate,
                total_wealth_gain=owner+heir+irmaa+estate))
    decomposition=pd.DataFrame(explanations);decomposition.to_csv(out/'wealth_difference_explained.csv',index=False)
    html='''<!doctype html><meta charset="utf-8"><title>Household A 模型核对</title>
<style>body{font:16px/1.7 system-ui;max-width:1250px;margin:40px auto;padding:0 24px;color:#172b3a}table{border-collapse:collapse;font-size:13px;width:100%;margin:24px 0}th,td{padding:9px;border-bottom:1px solid #dbe2e8;text-align:right}th{background:#edf3f7}h1,h2{color:#134b66}.scroll{overflow:auto}</style>
<h1>Household A：代码、年度明细与 Hold 基准核对</h1>
<p>2026-12-04 · 基于仓库保存的策略重新运行，未重新优化，未独立核验现行税法。</p>
<h2>结论</h2><p>三种继承人情景的原 RMD／支出 Hold 方案均没有额外 IRA 提款。因此加上明确的 RMD-only 约束后，原结果不变。主动提款再投资的 Hold 保留为敏感性分析，不作为 James 指定的主要基准。</p>
<p>新增 <code>simulate(..., hold_rmd_only=True)</code>：拒绝主动提款指令，并禁止从 IRA 追加提取来补足生活费或税款；可用应税资产和 Roth 支付，不足则判为不可行。默认调用保持兼容；本报告脚本明确使用新约束。</p>
<h2>1. 财富比较</h2><p>财富与差额单位为 2026 年美元；owner_extra_ira_nominal 为父母阶段超过 RMD 的名义提款合计。hold 为主动提款敏感性；hold_rmd_only 为主要基准。不是全局最优证明。</p><div class="scroll">'''
    html+=brief.to_html(index=False,float_format=lambda x:f'{x:,.2f}',border=0)
    html+='</div><h2>2. 财富差异来源</h2><p>相对 RMD-only Hold，正数提高终点财富，负数降低财富。各项为税款及其放弃的 6% 后续增长折算到 2026 年美元，不是当期税款，也不是简单累计税额。</p><div class="scroll">'
    html+=decomposition.to_html(index=False,float_format=lambda x:f'{x:,.2f}',border=0)
    html+='''</div><h2>3. 核算方法与检查</h2><p>12 份年度明细逐列与仓库已保存数值比较；重新运行三种继承人各五项 employer 检查，并通过仓库独立重算模块；核对年度资产恒等式、账户连续性及终点零税反事实财富分解。第十年传统 IRA 与 Roth 均已清空，故剩余传统 IRA 的终点税负为零，提款税已在年度税款中扣除，不能再扣一次。累计 RMD、转换和税款仅作解释指标，不能与期末账户相加。</p>
<h2>4. 边界与后续工作</h2><p>所有结果重放同一批保存决策，不把敏感性结果称为重新优化。父母与子女决策采用模拟加搜索；赠与策略的搜索自由度低于逐年转换。当前范围仍只有 Household A。税表未来推演、NY 边界、税务基础及收益实现假设仍沿用仓库设定，尚无独立税务专家复核。</p>
<p>建议提交 James：主要 RMD-only 比较、主动提款敏感性、财富来源分解；确认后再扩展 B/C/D。旧 checkpoint_v2.py 和旧报告保持原样作为历史记录，新报告由 review_household_a.py 生成。</p>
<p>复现：在仓库根目录安装项目与 test 依赖，运行 <code>python -m pytest -q</code>，再运行 <code>python scripts/review_household_a.py</code>。</p>'''
    (out/'Household_A_Review.html').write_text(html)
    print(brief.to_string(index=False));print('All 12 saved ledgers replayed and independently audited; 15 employer checks passed.')


if __name__=='__main__':main()
