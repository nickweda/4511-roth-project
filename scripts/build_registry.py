"""Rebuild lossless variable registry and ID-level V1 gap analysis from workbook."""
from pathlib import Path
import hashlib
import json
from collections import Counter
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

# Partial means only the stated V1 subset is implemented, never the entire workbook row.
COVERAGE = {
1: ('partial', 'Owner age only; spouse deferred'), 2: ('partial', 'Single filing only; transitions deferred'),
3: ('partial', 'Fixed owner death year; spouse and mortality deferred'),
5: ('partial', 'One fully pretax IRA; spouse accounts deferred'),
6: ('implemented', 'Existing Roth and first-Roth year; qualification guard'),
7: ('partial', 'Cash-like taxable account with exogenous net return; securities deferred'),
11: ('partial', 'Exogenous ordinary owner income path; no employment model'),
14: ('partial', 'Pension can enter ordinary income; survivor benefit deferred'),
20: ('partial', 'Exactly one heir receives 100%'), 21: ('implemented', 'Owner/heir ages and age gap'),
22: ('implemented', 'Scalar or ten-year ordinary income path'), 23: ('partial', 'Single status only'),
25: ('partial', 'Adult non-EDB only; spouse, disability and other EDB cases excluded'),
28: ('partial', 'Heir net taxable return assumption; no endogenous drag'),
29: ('partial', 'Common terminal date fixed to death year + 10'),
30: ('partial', 'Federal ordinary brackets with assumed indexing; no spouse transitions'),
31: ('implemented', 'Standard and age-65 additional deduction'),
38: ('partial', 'External tax file; projected fixed rates, no year-specific regime path'),
39: ('implemented', 'Configurable deterministic annual bracket/deduction indexing'),
47: ('partial', '1951–1958/1960+ cohorts, starts strictly after RBD; 1959 final-rule status unverified'),
48: ('implemented', 'Uniform table ages 72–120+'),
50: ('implemented', 'Single Life table and annual decrement'),
51: ('partial', 'After-RBD enforced; before-RBD cases deferred'),
53: ('implemented', 'Qualified Roth distributed at year ten, no annual RMDs'),
54: ('partial', 'Require qualified five-year clock; early-access cases unsupported'),
55: ('implemented', 'Irreversible nonnegative conversions'),
56: ('implemented', 'RMD separate from conversion, paid before conversion'),
57: ('partial', 'Hard annual RMD feasibility; no penalty computation'),
68: ('partial', 'Deterministic annual account-specific returns'),
70: ('partial', 'Bracket indexing only; spending/exemptions deferred'),
72: ('partial', 'Exogenous net taxable return, no yield/turnover model'),
75: ('partial', 'Annual owner conversions optimized; survivor deferred'),
77: ('implemented', 'RMD-only owner benchmark'),
78: ('partial', 'Explicit cash budget and IRA cash withdrawals; no sale/basis model'),
80: ('implemented', 'Ten annual withdrawals jointly optimized with conversions'),
81: ('partial', 'Convert/hold/retained cash withdrawal mix; lifetime gifts deferred'),
82: ('partial', 'Bracket-fill heuristic and fixed-schedule optimizer constraints; no IRMAA cap'),
83: ('partial', 'Nominal ordinary taxes only; PV, IRMAA/state/estate deferred'),
84: ('partial', 'Common-date wealth in V1 scope; gifting/estate omitted'),
85: ('deferred', 'No spending model; other income assumed consumed after baseline tax'),
86: ('partial', 'V1 strategy ranking only; household segmentation deferred')}
UNSUPPORTED = {9,26,37,46,49,67}


def build():
    source = ROOT/'data/Columbia_Roth_Project_Model_Variables.xlsx'
    sheets = {name: frame.fillna('') for name, frame in pd.read_excel(source, sheet_name=None).items()}
    assert {'Read Me','Summary','Variables'} <= sheets.keys()
    frame = sheets['Variables']
    assert len(frame) == 90 and frame['ID'].is_unique
    records = json.loads(frame.to_json(orient='records', force_ascii=False))
    registry = dict(source=source.name, sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                    variable_count=len(records), priority_counts=dict(Counter(frame['Priority'])),
                    variables=records)
    (ROOT/'data/variable_registry.json').write_text(json.dumps(registry, indent=2, ensure_ascii=False)+'\n')
    frame.to_csv(ROOT/'data/variable_registry.csv', index=False)
    rows = []
    for record in records:
        i = record['ID']
        status, detail = COVERAGE.get(i, ('unsupported', 'Outside planned household V1/Phase 2 implementation; future extension') if i in UNSUPPORTED else ('deferred', 'Deferred beyond V1; see workbook treatment and Phase 2 roadmap'))
        rows.append({'ID':i, 'Variable':record['Variable'], 'Priority':record['Priority'], 'V1 status':status, 'Scope / gap':detail})
    gaps = pd.DataFrame(rows)
    gaps.to_csv(ROOT/'docs/gap_analysis.csv', index=False)
    lines = ['# Workbook coverage (generated)', '', 'Partial coverage is not full Core compliance. Deferred includes workbook Core variables intentionally postponed by the requested V1.', '', '| ID | Variable | Priority | V1 status | Scope / gap |', '|---|---|---|---|---|']
    lines += ['| '+' | '.join(str(v).replace('|','/') for v in row.values())+' |' for row in rows]
    (ROOT/'docs/gap_analysis.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({'priorities':registry['priority_counts'], 'coverage':dict(Counter(gaps['V1 status']))}, indent=2))

if __name__ == '__main__':
    build()
