"""Employer workbook is the single source of household and case inputs."""
from dataclasses import dataclass
from pathlib import Path
import hashlib
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / 'data/ProjectC_Scope_and_Sample_Data_v2.xlsx'
SHEETS = ('Read Me', 'Core Variables', 'Tax Rules', 'Sample Households', 'Heir Profiles',
          'Base Cases', 'Validation Checks', 'Out of Scope', 'Assumptions Log')

@dataclass(frozen=True)
class Person:
    birth: int
    death_age: int
    ira: float
    ss: float
    claim_age: int

    @property
    def death_year(self):
        return self.birth + self.death_age

@dataclass(frozen=True)
class Household:
    key: str
    description: str
    state: str
    status: str
    people: tuple[Person, ...]
    roth: float
    taxable: float
    basis: float
    other: float
    spending: float

    @property
    def death_year(self):
        return max(p.death_year for p in self.people)

@dataclass(frozen=True)
class Heirs:
    key: str
    income: float
    status: str
    state: str
    count: int
    age_gap: int = 30

@dataclass
class Scope:
    households: dict
    heirs: dict
    cases: list
    sheets: dict
    sha256: str


def load_workbook_scope(path=WORKBOOK):
    path = Path(path)
    w = load_workbook(path, data_only=True)
    if tuple(w.sheetnames) != SHEETS:
        raise ValueError('Expected all nine employer V2 worksheets in their original order')
    sheets = {s.title: list(s.values) for s in w}
    households = {}
    rows = sheets['Sample Households']
    for col, key in enumerate(rows[0][2:], 2):
        fields = {r[0]: r[col] for r in rows[1:] if r[0]}
        people = []
        for n in (1, 2):
            prefix = f'Spouse {n} '
            if fields[prefix+'birth year'] == 'n/a':
                continue
            people.append(Person(*(fields[prefix+k] for k in (
                'birth year', 'assumed death age', 'traditional IRA',
                "Social Security benefit (today's $)", 'SS claiming age'))))
        households[key] = Household(key, fields['Description'], fields['Owner state'],
            fields['Filing status'].lower(), tuple(people), fields['Roth IRA (household)'],
            fields['Taxable account'], fields['Taxable account cost basis'],
            fields['Other estate assets (home, etc.)'], fields["Annual spending, after tax (today's $)"])
    heirs = {r[0].split()[0]: Heirs(r[0].split()[0], r[1], r[2].lower(), r[3], r[4])
             for r in sheets['Heir Profiles'][1:] if r[0]}
    cases = [dict(case=r[0], household=r[1], heirs=r[2].split()[0], hypothesis=r[3])
             for r in sheets['Base Cases'][1:] if r[1] in households]
    for h in households.values():
        if not 0 <= h.basis <= h.taxable or min(h.roth,h.other,h.spending) < 0:
            raise ValueError('Invalid workbook account inputs')
        if h.status not in ('mfj','single') or len(h.people) != (2 if h.status=='mfj' else 1):
            raise ValueError('Invalid filing status / spouse count')
    w.close()
    return Scope(households, heirs, cases, sheets, hashlib.sha256(path.read_bytes()).hexdigest())
