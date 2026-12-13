"""Render presentation-only diagrams and summarize existing results; never run the model."""
from pathlib import Path
import ast
import base64
import hashlib
import io
import json
import zipfile
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
BLUE = '#153654'
INK = '#25445b'
GRAY = '#536b7c'
TEAL = '#278078'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'svg.fonttype': 'none'})


def label(ax, x, y, text, size=30, color=INK, weight='normal', ha='left'):
    return ax.text(x, y, text, fontsize=size * .72, color=color, weight=weight,
                   va='top', ha=ha, linespacing=1.35)


def card(ax, x, y, w, h, number, title, kind='calculation'):
    fill, edge = {'input': ('#f3f6fa', '#a5b6c6'),
                  'calculation': ('#eef4fb', '#4c7197'),
                  'decision': ('#eaf5f3', TEAL),
                  'output': ('#f3f6fa', '#4c7197')}[kind]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0,rounding_size=18',
                              facecolor=fill, edgecolor=edge, linewidth=1.6))
    label(ax, x+26, y+24, f'{number}  {title}', 29 if w == 460 else 35, BLUE, 'bold')


def arrow(ax, points, color=GRAY, dashed=False):
    for a, b in zip(points[:-2], points[1:-1]):
        ax.plot([a[0], b[0]], [a[1], b[1]], color=color, linewidth=2,
                linestyle='--' if dashed else '-')
    ax.add_patch(FancyArrowPatch(points[-2], points[-1], arrowstyle='-|>',
                                mutation_scale=17, linewidth=2, color=color,
                                linestyle='--' if dashed else '-'))


def architecture():
    fig = plt.figure(figsize=(19.2, 10.8), dpi=100, facecolor='white')
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 1920); ax.set_ylim(1080, 0); ax.axis('off')
    label(ax, 60, 45, 'From family finances to an inheritance strategy', 48, BLUE, 'bold')
    label(ax, 60, 113, 'Roth conversion, withdrawal sequencing & lifetime gifting  |  12 completed base cases', 29, GRAY)
    for x, name, color in [(60, 'INPUTS / OUTPUTS', '#a5b6c6'), (480, 'FINANCIAL CALCULATIONS', '#4c7197'),
                            (1060, 'POLICY DECISIONS / SEARCH', TEAL)]:
        ax.plot([x, x+36], [190, 190], lw=7, color=color, solid_capstyle='round')
        label(ax, x+52, 175, name, 24, GRAY)

    card(ax, 60, 250, 410, 630, 1, 'Model Inputs', 'input')
    for y, text in [(340, '4 households ×\n3 heir profiles (12 cases)'), (440, 'Balances, basis & income'),
                    (511, 'Ages, deaths & spending'), (582, 'Federal & state tax rules'),
                    (653, '6% return; 2.5% inflation'), (724, 'Estate & gift tax exposure')]:
        label(ax, 86, y, text, 29)
    label(ax, 86, 810, 'Fixed returns and death ages', 25, GRAY)

    card(ax, 530, 250, 790, 300, 2, 'Financial Simulation Engine')
    for y, text in [(329, 'Annual balances, growth & funded spending'),
                    (377, 'RMDs, income taxes & Medicare surcharges'),
                    (425, 'Spousal rollover & estate transfers'),
                    (473, 'Heirs: 10-year IRA window; tax & reinvestment')]:
        label(ax, 556, y, text, 30)
    card(ax, 530, 670, 790, 260, 3, 'Optimization Engine', 'decision')
    for y, text in [(747, 'Search conversion, gift & heir withdrawal policies'),
                    (793, 'Finite policy grid + one annual conversion sweep'),
                    (839, 'Require funded spending, RMDs & year-10 clearance'),
                    (885, 'Retain the best feasible tested policies')]:
        label(ax, 556, y, text, 28)

    card(ax, 1400, 250, 460, 300, 4, 'Strategy Comparison')
    for y, text in [(329, 'Hold (owner RMDs only)'), (371, 'Roth conversions / Gifts'),
                    (413, 'After-tax terminal wealth'), (455, 'Same date within each case'),
                    (497, '2026 purchasing power')]:
        label(ax, 1426, y, text, 28)
    card(ax, 1400, 670, 460, 260, 5, 'Final Outputs', 'output')
    for y, text in [(747, '12 winners; $ / % gain vs Hold'), (790, '36 annual policy ledgers'),
                    (833, 'Sensitivity replays'), (876, 'Advisor framework*')]:
        label(ax, 1426, y, text, 28)

    arrow(ax, [(470, 395), (530, 395)])
    arrow(ax, [(470, 820), (530, 820)])
    arrow(ax, [(660, 670), (660, 550)], TEAL)
    label(ax, 640, 580, 'Candidate\npolicies', 25, TEAL, ha='right')
    arrow(ax, [(1120, 550), (1120, 670)])
    label(ax, 1141, 580, 'Wealth &\nfeasibility', 25, GRAY)
    arrow(ax, [(1320, 790), (1358, 790), (1358, 590), (1630, 590), (1630, 550)], TEAL)
    label(ax, 1365, 560, 'Best tested per strategy', 24, TEAL)
    arrow(ax, [(1760, 550), (1760, 670)])
    label(ax, 1781, 584, 'Results', 23, GRAY)

    label(ax, 60, 974, 'Best tested policies; no global optimum claimed. Sensitivities replay saved policies without reoptimization.', 25, GRAY)
    label(ax, 60, 1018, '*Advisor framework is a presentation summary of existing results, not an automated model component.', 24, GRAY)
    for ext in ('svg', 'png'):
        fig.savefig(OUT/f'architecture.{ext}', dpi=200, facecolor='white')
    # A PDF offers an additional vector fallback without an external renderer.
    fig.savefig(OUT/'architecture.pdf', facecolor='white')
    plt.close(fig)


def saved_evidence():
    # Parse literals only. Do not execute the restore program or write archive contents.
    tree = ast.parse((ROOT/'reports/checkpoint2/restore_checkpoint2.py').read_text())
    literals = {n.targets[0].id: ast.literal_eval(n.value) for n in tree.body
                if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)}
    raw = base64.b64decode(literals['DATA'])
    assert hashlib.sha256(raw).hexdigest() == literals['SHA256']
    z = zipfile.ZipFile(io.BytesIO(raw))
    table = pd.read_csv(ROOT/'reports/checkpoint2/comparison.csv')
    archived = pd.read_csv(io.BytesIO(z.read('results/twelve_case_baseline/comparison.csv')))
    pd.testing.assert_frame_equal(table, archived)
    controls = json.loads(z.read('results/twelve_case_baseline/run_inputs.json'))
    assert controls['workbook_sha256'] == hashlib.sha256((ROOT/'data/ProjectC_Scope_and_Sample_Data_v2.xlsx').read_bytes()).hexdigest()
    checks = []
    for r in table.itertuples():
        f = pd.read_csv(io.BytesIO(z.read(f'results/twelve_case_baseline/annual_ledgers/{r.case}_{r.strategy}.csv')))
        last = f.iloc[-1]
        assert abs(last.traditional)+abs(last.roth) < .02
        assert abs(last.ending_family/1.025**(int(last.year)-2026+1)-r.wealth_2026) < .02
        assert int(last.year) == r.terminal_year
        assert f.reconciliation_residual.abs().max() < .02
        if r.strategy == 'hold':
            owner = f[f.phase == 'owner']
            assert (owner.withdrawal-owner.required_distribution).abs().max() < .02
        base = table[(table.case == r.case) & (table.strategy == 'hold')].iloc[0].wealth_2026
        assert abs(r.margin_vs_hold-(r.wealth_2026-base)) < .02
        assert abs(r.margin_percent-100*(r.wealth_2026/base-1)) < 1e-9
        checks.append({'case': r.case, 'strategy': r.strategy, 'annual_rows': len(f), 'terminal_year': int(last.year), 'passed': True})
    winners = table.loc[table.groupby('case').wealth_2026.idxmax()].copy().sort_values('case')
    assert len(winners) == 12 and len(table) == 36
    assert all(winners.strategy == winners.winner)
    winners[['case', 'strategy', 'wealth_2026', 'terminal_year', 'margin_vs_hold', 'margin_percent']].to_csv(OUT/'winners_vs_hold.csv', index=False)
    paths = [p for folder in ('src', 'scripts', 'docs', 'tests', 'config') for p in (ROOT/folder).rglob('*')
             if p.is_file() and p.suffix in ('.py', '.md', '.csv', '.json')]
    paths += list((ROOT/'data').glob('*.xlsx')) + [ROOT/'README.md']
    paths += [ROOT/'reports/checkpoint2'/n for n in ('comparison.csv', 'Checkpoint2_Report.html', 'verification.json', 'targeted_tax_review.csv', 'same_controls_sensitivity.csv', 'sensitivity_winners.csv', 'restore_checkpoint2.py')]
    evidence = {'prepared_date': '2026-12-12', 'scope': 'Twelve-case checkpoint 2 extension',
                'archive_sha256': literals['SHA256'], 'archive_read_only': True,
                'saved_comparison_matches_archive': True, 'workbook_checksum_matches_saved_controls': True,
                'saved_ledger_checks': checks, 'model_search_rerun': False,
                'source_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(set(paths))},
                'limitations': 'Presentation checks confirm saved-data consistency, not independent tax correctness or global optimality.'}
    (OUT/'review_evidence.json').write_text(json.dumps(evidence, indent=2)+'\n')
    return winners


def advisor(winners):
    fig = plt.figure(figsize=(8.5, 11), facecolor='white')
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 850); ax.set_ylim(1100, 0); ax.axis('off')
    label(ax, 50, 42, 'Advisor discussion framework', 31, BLUE, 'bold')
    label(ax, 50, 86, 'Presentation synthesis of the saved twelve-case results', 17, GRAY)
    label(ax, 50, 132, '1  Match the household and heirs', 23, BLUE, 'bold')
    label(ax, 50, 168, 'A: MA couple, typical balance sheet   |   B: MA couple, federally taxable estate\nC: PA single retiree   |   D: NY couple, modest IRA\nH1: $70k / Single / FL   |   H2: $220k / MFJ / NY   |   H3: $750k / MFJ / NY\nHeir income is per tax household in 2026 dollars; two equal heirs.', 17)
    label(ax, 50, 285, '2  Use the best tested pathway as a starting point', 23, BLUE, 'bold')
    label(ax, 50, 323, 'Gains below are over RMD-only Hold, in January 1, 2026 purchasing power.', 17)
    cols = [50, 160, 330, 540, 690]
    for x, t in zip(cols, ['Case', 'Leader', 'Gain vs Hold', 'Gain %', 'End year']):
        label(ax, x, 365, t, 18, BLUE, 'bold')
    lines = ['# Advisor discussion framework', '', 'Presentation synthesis of existing results; not an automated model output.', '',
             'Match A/B/C/D and H1/H2/H3 to the workbook profiles. All amounts below are combined wealth of both heirs in January 1, 2026 purchasing power.', '',
             '| Case | Best tested pathway | Gain over Hold | Gain % | Terminal year |', '|---|---|---:|---:|---:|']
    for i, r in enumerate(winners.itertuples()):
        leader = 'Convert' if r.strategy == 'convert' else 'Gift'
        values = [r.case, leader, f'${r.margin_vs_hold:,.0f}', f'{r.margin_percent:.2f}%', str(r.terminal_year)]
        y = 400+i*27
        for x, t in zip(cols, values): label(ax, x, y, t, 17)
        lines.append(f'| {r.case} | {leader} | ${r.margin_vs_hold:,.0f} | {r.margin_percent:.2f}% | {r.terminal_year} |')
    label(ax, 50, 752, '3  Review the annual policy and robustness evidence', 23, BLUE, 'bold')
    label(ax, 50, 790, 'Check conversion/gift timing, owner liquidity, survivor filing status and estate taxes.\nBoth saved sensitivity alternatives preserve all twelve leading pathways;\ncontrols were held fixed, so these are not new optimized recommendations.', 17)
    label(ax, 50, 883, '4  Interpret within the tested scope', 23, BLUE, 'bold')
    label(ax, 50, 920, 'C-H1 has only a 1.41% conversion edge over Hold. Workbook directions are\nhypotheses: D-H1/D-H2 favor conversions in the saved results. These cases\ndo not establish a universal rule based only on the heir tax bracket.\nFinite search, fixed markets/deaths and documented tax simplifications apply.\nSelected formula checks do not constitute a complete independent tax audit.', 17)
    label(ax, 50, 1060, 'Source: reports/checkpoint2/comparison.csv and sensitivity_winners.csv', 14, GRAY)
    fig.savefig(OUT/'advisor_framework.pdf', facecolor='white')
    fig.savefig(OUT/'advisor_framework.png', dpi=160, facecolor='white')
    plt.close(fig)
    lines += ['', 'Review annual policy schedules, owner liquidity, survivor filing status and estate taxes. Both saved sensitivity alternatives preserve the twelve leading pathways without reoptimization.', '',
              'C-H1 has only a 1.41% conversion edge over Hold. Workbook directions are hypotheses; D-H1/D-H2 favor conversion in these results. No universal bracket rule or global optimum is established. These are research results under fixed returns/deaths and documented tax simplifications; selected formula checks are not a full independent tax audit.', '',
              'Source: reports/checkpoint2/comparison.csv and sensitivity_winners.csv.']
    (OUT/'advisor_framework.md').write_text('\n'.join(lines)+'\n')


if __name__ == '__main__':
    architecture()
    advisor(saved_evidence())
    print('Created 16:9 SVG, 3840x2160 PNG, vector PDF, one-page advisor framework and read-only source evidence.')
