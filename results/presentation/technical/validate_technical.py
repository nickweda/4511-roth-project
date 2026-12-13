"""Read-only evidence checks; writes only this presentation's validation files."""
from pathlib import Path
import ast, base64, hashlib, io, json, zipfile
import pandas as pd
from PIL import Image
from pptx import Presentation
from openpyxl import load_workbook
import xml.etree.ElementTree as ET

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]

def main():
    source_map={}
    for p in [*list((ROOT/'src/rothopt').glob('*.py')), *list((ROOT/'scripts').glob('*.py'))]:
        tree=ast.parse(p.read_text()); names={}
        for n in tree.body:
            if isinstance(n,(ast.FunctionDef,ast.ClassDef)):
                names[n.name]=n.lineno
                if isinstance(n,ast.ClassDef):
                    for m in n.body:
                        if isinstance(m,ast.FunctionDef):names[n.name+'.'+m.name]=m.lineno
        source_map[str(p.relative_to(ROOT))]=names
    (OUT/'source_map.json').write_text(json.dumps(source_map,indent=2)+'\n')
    tree=ast.parse((ROOT/'reports/checkpoint2/restore_checkpoint2.py').read_text())
    vals={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.value,ast.Constant)}
    raw=base64.b64decode(vals['DATA']);assert hashlib.sha256(raw).hexdigest()==vals['SHA256']
    z=zipfile.ZipFile(io.BytesIO(raw))
    comparison=pd.read_csv(ROOT/'reports/checkpoint2/comparison.csv')
    pd.testing.assert_frame_equal(comparison,pd.read_csv(io.BytesIO(z.read('results/twelve_case_baseline/comparison.csv'))))
    controls=json.loads(z.read('results/twelve_case_baseline/run_inputs.json'))
    assert controls['workbook_sha256']==hashlib.sha256((ROOT/'data/ProjectC_Scope_and_Sample_Data_v2.xlsx').read_bytes()).hexdigest()
    w=load_workbook(ROOT/'data/ProjectC_Scope_and_Sample_Data_v2.xlsx',data_only=True)
    assert len(w.sheetnames)==9
    rows=list(w['Sample Households'].values)
    households={key:{r[0]:r[col] for r in rows[1:] if r[0]} for col,key in enumerate(rows[0][2:],2)}
    w.close()
    saved_checks=[]
    taxcols=['federal_income_tax','state_income_tax','irmaa','gift_tax','federal_estate_tax','state_estate_tax','lifetime_heir_federal_tax','lifetime_heir_state_tax','lifetime_heir_irmaa']
    for r in comparison.itertuples():
        f=pd.read_csv(io.BytesIO(z.read(f'results/twelve_case_baseline/annual_ledgers/{r.case}_{r.strategy}.csv')))
        growth=.06*(f.opening_traditional+f.opening_roth+f.opening_taxable+f.opening_heir_taxable)+.025*f.opening_other
        assert (f.investment_growth-growth).abs().max()<.02
        assert (f.traditional-(1.06*f.opening_traditional-f.withdrawal-f.conversion)).abs().max()<.02
        assert (f.roth-(1.06*f.opening_roth+f.conversion-f.roth_distribution)).abs().max()<.02
        assert (f.ending_family-(f.beginning_family+f.investment_growth+f.social_security-f.spending-f[taxcols].sum(axis=1))).abs().max()<.02
        last=f.iloc[-1]
        assert abs(last.traditional)+abs(last.roth)+abs(last.taxable)+abs(last.other)<.02
        assert abs(last.heir_taxable/1.025**(int(last.year)-2025)-r.wealth_2026)<.02
        policy=controls['policies'][r.case][r.strategy]
        assert not any(policy.get(key) for key in ('owner_distribution_amounts','conversion_amounts','withdrawal_fractions','roth_fractions'))
        owner=f[f.phase=='owner'];heir=f[f.phase=='heir'];death=int(owner.iloc[-1].year)
        for row in heir.itertuples():
            k=row.year-death;available=row.opening_traditional*1.06
            expected=available if k==10 else max(row.required_distribution,available/(11-k)) if policy['pattern']=='even' else row.required_distribution
            assert abs(row.withdrawal-min(available,expected))<.02
            assert abs(row.roth_distribution-(row.opening_roth*1.06 if k==10 else 0))<.02
        if r.strategy=='hold':assert (owner.withdrawal-owner.required_distribution).abs().max()<.02
        if r.strategy=='gift':
            fields=households[r.case[0]]
            deaths=[fields['Spouse 1 birth year']+fields['Spouse 1 assumed death age']]
            if fields['Spouse 2 birth year']!='n/a':deaths.append(fields['Spouse 2 birth year']+fields['Spouse 2 assumed death age'])
            for row in owner.itertuples():
                g=(row.opening_traditional*1.06-row.required_distribution)*policy['fraction']
                if policy['capped']:g=min(g,19000*1.025**(row.year-2026)*2*sum(d>=row.year for d in deaths))
                assert abs(g-row.gift)<.02
        saved_checks.append({'case':r.case,'strategy':r.strategy,'years':len(f),'passed':True})
    # Structural counts taken from the actual runner's for-loop literals.
    tree=ast.parse((ROOT/'scripts/run_twelve_cases.py').read_text())
    loops=[ast.literal_eval(n.iter) for n in ast.walk(tree) if isinstance(n,ast.For) and isinstance(n.iter,ast.Tuple)]
    assert ('even','rmd_lump') in loops and (.12,.22,.24,.32) in loops
    assert (.0025,.005,.01,.025,.05,.1,.2,.5,1.) in loops
    assert (0.,.12,.22,.24,.32) in loops
    prs=Presentation(OUT/'technical_architecture.pptx');assert len(prs.slides)==4
    assert abs(prs.slide_width/prs.slide_height-16/9)<1e-6
    with zipfile.ZipFile(OUT/'technical_architecture.pptx') as ppt:
        assert not any(n.startswith('ppt/media/') for n in ppt.namelist())
    native_shapes=[len(s.shapes) for s in prs.slides]
    assert all(n>20 for n in native_shapes)
    svgs=sorted(OUT.glob('*.svg'));assert len(svgs)==4
    for p in svgs:
        root=ET.parse(p).getroot();assert root.attrib['viewBox']=='0 0 1600 900'
        assert root.findall('{http://www.w3.org/2000/svg}text')
        assert not root.findall('.//{http://www.w3.org/2000/svg}image')
        assert Image.open(p.with_suffix('.png')).size==(3840,2160)
        assert p.with_suffix('.mmd').exists()
    build=json.loads((OUT/'build_checks.json').read_text())
    assert all(not issues for issues in build['text_fit_problems'].values()),build['text_fit_problems']
    assert all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in build['sources_sha256'].items())
    report={'passed':True,'model_or_search_rerun':False,'archive_read_in_memory_only':True,
            'saved_ledger_formula_checks':saved_checks,'initial_candidates_per_case':46,
            'pptx_slides':4,'native_shapes_per_slide':native_shapes,'raster_images_in_pptx':0,
            'editable_svgs':4,'png_dimensions':[3840,2160],
            'validation_scope':'Saved-result accounting/policy equations, structural algorithm literals and presentation structure; not a tax audit or search optimality proof.'}
    (OUT/'validation_report.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Passed: 36 saved ledgers; policy formulas; 4 native PowerPoint slides; 4 editable SVGs/4K PNGs; source integrity and text fit.')

if __name__=='__main__':main()
