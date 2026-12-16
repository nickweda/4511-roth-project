"""Presentation-only scene renderer. No simulator or search calls."""
from pathlib import Path
import ast
import hashlib
import json
import sys
from html import escape
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.oxml.xmlchemy import OxmlElement

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
COLORS = {'gray': ('#f3f5f8','#93a5b5'), 'blue': ('#edf4fc','#47719a'), 'teal': ('#e9f5f2','#278078')}
NAVY, INK = '#153654', '#25445b'

def node(id, x, y, w, h, title, body, kind='blue', size=23):
    return dict(id=id,x=x,y=y,w=w,h=h,title=title,body=body,kind=kind,size=size)

def edge(a,b,pts,label='',pos=None):return dict(a=a,b=b,pts=pts,label=label,pos=pos)

def grid_nodes(items):
    return [node(i,40+520*(j%3),155+355*(j//3),480,285,t,b,k,min(s,20)) for j,(i,t,b,k,s) in enumerate(items)]

SLIDES = [
 dict(name='A_mathematical_architecture',title='A  |  Mathematical optimization architecture',
 subtitle='Simulation-defined policy optimization: maximize wealth over tested feasible policies',
 nodes=grid_nodes([
 ('inputs','Parameters θ','Tᵢ, R, C, B, P: balances and basis\nSS benefits, heir income, spending S₀\nBirth years; fixed death ages; states\nr = 6%; π = 2.5%; fₜ = 1.025^(t−2026)\nIncome, gift and estate tax parameters\nPerson / Household / Heirs / Scope','gray',23),
 ('controls','Policy controls p','Convert: bracket target bₜ → amount cₜ\nGift: fraction q + cap flag → gift gₜ\nHeirs: even or RMD-then-lump pattern\nAnnual bₜ refined; q fixed across years\nFunding order fixed: taxable → IRA → Roth\nNo free annual heir-withdrawal search','teal',22),
 ('sim','State trajectory • simulate(θ, p)','xₜ = (Tᵢ, R, C, B, P, G, GB)ₜ\nAlso: gifts, DSUE, tax/MAGI history, IRD\nFiling status and phase follow death dates\nGrowth → transactions → taxes → death\nxₜ = Fₜ(xₜ₋₁, p; θ)\nFₜ includes scalar tax-funding roots','blue',23),
 ('feasible','Simulator feasibility','RMDs taken before conversions\nSpending + tax obligations fully funded\nAccount/basis checks ≥ −$0.02 tolerance\nHold: no extra owner IRA withdrawals\nInherited T and R empty by year 10\nReject unsupported estate funding/taxes','blue',23),
 ('search','Best tested policy','p* = argmax J(p), p ∈ tested feasible set\n46 initial candidates + annual bₜ sweep\nSearch each strategy; compare 3 leaders\nSimulator returns Result(policy, annual,\nnominal, real); reject infeasible policies\nNo LP, dynamic program or MIP here','teal',23),
 ('objective','After-tax terminal objective','H = final owner death year + 10\nJ(p) = (G_H+C_H+P_H) / 1.025^(H−2025)\nAt H: T_H = R_H = 0; C_H = P_H = 0\nJ(p) = G_H / 1.025^(H−2025)\nFull taxable sale; incremental taxes paid\nG aggregates wealth of both equal heirs','gray',22),
 ]),
 edges=[edge('inputs','controls',[(520,295),(560,295)]),edge('controls','sim',[(1040,295),(1080,295)]),
 edge('sim','objective',[(1320,440),(1320,510)]),edge('objective','search',[(1080,650),(1040,650)]),
 edge('feasible','search',[(520,650),(560,650)]),edge('sim','feasible',[(1100,440),(1100,475),(280,475),(280,510)],'Feasibility', (675,450)),
 edge('search','controls',[(800,510),(800,440)],'Next policy',(820,471))],
 footer='Sources: scope_v2.load_workbook_scope; engine_extended.simulate / _settle; run_twelve_cases.run. Not the historical V1 formulation.'),

 dict(name='B_annual_simulation',title='B  |  Annual simulation: actual execution order',
 subtitle='One policy evaluation spans 2026 through final death + 10; all flows and deaths occur at year end',
 nodes=[
 node('open',40,145,1520,140,'1  Snapshot opening state → grow assets → branch by year',
      'Save opening Tᵢ, R, C, P, G. Grow Tᵢ, R, C, G by 1.06; P by 1.025; B and GB do not grow.\nOwner branch if t ≤ d (including death year); otherwise heir year k = t − d ∈ {1,…,10}.', 'gray',24),
 node('owner',40,320,720,305,'2A  Owner / survivor branch',
      'Alive set → status, SS, Sₜ = S₀fₜ, lagged IRMAA\nRMDᵢ = opening Tᵢ / Uniform(ageᵢ); deduct first\nGenerate cₜ or gₜ; allocate IRA removals pro rata\n_settle: solve taxable-sale / extra-IRA tax loops\nTₜ = 1.06Tₜ₋₁ − RMD − cₜ − gₜ − eₜ\nRₜ = 1.06Rₜ₋₁ + cₜ − Roth funding draw\nC ← C⁺ − s + z; B ← B − s(1−α) + z\nG ← G⁺ + gₜ; GB ← GB + gₜ', 'blue',22),
 node('heir',840,320,720,305,'2B  Heir branch • ten-year window',
      'Move grown C to G once in year 1; transfer B to GB\nCompute inherited minimum mₖ on opening T\nChoose wₖ; k = 10 forces w₁₀ = grown T\nRoth draw vₖ = 0 for k < 10; v₁₀ = grown R\nCompute IRMAA → IRD deduction → incremental tax\nSell G if funding shortfall; sell all G at k = 10\nTₜ = 1.06Tₜ₋₁ − wₖ; Rₜ = 1.06Rₜ₋₁ − vₖ\nG ← G − s + z; GB ← GB − s(1−α) + z', 'blue',22),
 node('death',40,675,720,165,'3A  After settlement: apply death-year events',
      'First death: rollover; half taxable gain step-up\nFinal death: estate tax → IRD pool → liquidity check\nThen C ← C + P − estate tax; P = 0; B = C', 'blue',23),
 node('ledger',840,675,720,165,'4  Reconcile → append ledger → next year',
      'Check family conservation and nonnegative states\nRecord balances, basis, flows, taxes and transfers\nAdvance year; at H verify inherited T = R = 0', 'gray',23),
 ],
 edges=[edge('open','owner',[(400,285),(400,320)],'t ≤ d',(420,289)),edge('open','heir',[(1200,285),(1200,320)],'t > d',(1220,289)),
 edge('owner','death',[(400,625),(400,675)]),edge('heir','ledger',[(1200,625),(1200,675)]),
 edge('death','ledger',[(760,750),(840,750)]),edge('ledger','open',[(1560,750),(1580,750),(1580,125),(800,125),(800,145)])],
 footer='Source: engine_extended.simulate / _settle. Taxes and funding are solved together; no later independent “tax payment” pass.'),

 dict(name='C_search_algorithm',title='C  |  Finite grid + one annual conversion sweep',
 subtitle='Exact twelve-case runner • outer loop: four households × three heir profiles',
 nodes=grid_nodes([
 ('grid','1  Generate 46 initial policies','For pattern in {even, rmd_lump}:\n  Hold: 1\n  Convert: b ∈ {12,22,24,32}% → 4\n  Gift: 2 cap flags × 9 fractions → 18\nTotal = 2 × (1 + 4 + 18) = 46\nq ∈ {.0025,.005,.01,.025,.05,.1,.2,.5,1}','teal',22),
 ('eval','2  Evaluate through simulation','Hold sets hold_rmd_only = True\nEach call builds a full annual ledger\nFundingError / NotImplementedError:\n  log rejected policy; return None\nFeasible result: append to candidates\nOther errors propagate; no silent repair','blue',23),
 ('best','3  Rank within each strategy','best[s] = max(feasible candidates of s,\n                       key = Result.real)\ns ∈ {hold, convert, gift}\ncurrent ← best[convert]\ntargets ← [current.bracket] × N\nN = d − 2026 + 1 owner years','teal',23),
 ('export','6  Compare, export, next case','best[convert] ← current\nWinner = max wealth among 3 leaders\n$ gain = J(strategy) − J(hold)\n% gain = 100 × (J(strategy)/J(hold) − 1)\nSave policies + 36 ledgers across 12 cases\nB: 9 extra saved-policy no-IRD replays','gray',22),
 ('accept','5  Accept strict improvements','If feasible and trial.real > current.real\n                                      + $0.01:\n  current ← trial; targets ← trial targets\nElse retain incumbent unchanged\nContinue b, then advance owner year i\nNo second sweep; no global certificate','teal',23),
 ('sweep','4  Annual conversion sweep','For i = 0,…,N−1:\n  For b in {0,12,22,24,32}%:\n    skip if b == targets[i]\n    trial ← targets; trial[i] ← b\n    evaluate(replace(current.policy,\n                              targets = trial))','teal',23),
 ]),
 edges=[edge('grid','eval',[(520,295),(560,295)]),edge('eval','best',[(1040,295),(1080,295)]),
 edge('best','sweep',[(1320,440),(1320,510)]),edge('sweep','accept',[(1080,650),(1040,650)]),
 edge('accept','export',[(560,650),(520,650)]),edge('accept','sweep',[(800,795),(800,825),(1320,825),(1320,795)],'Next b / i',(975,828))],
 footer='4–5 trials/year → 46 + [4N,5N] main calls/case. SciPy brentq: scalar roots inside simulation only. No DP, MIP or SciPy search solver.'),

 dict(name='D_tax_inheritance',title='D  |  Tax and inheritance mechanics',
 subtitle='Account identity matters: traditional IRA is pretax; qualified Roth is tax-free; taxable assets carry basis',
 nodes=[
 node('original',40,155,350,245,'Original owner(s)',
      'MFJ; Single after first death\nHousehold C starts Single\nRMD → policy → funding\nIRA ordinary income taxable\nConvert: T → R\nGift: T → taxed cash → G', 'blue',21),
 node('survivor',430,155,350,245,'Spouse • if applicable',
      'Death-year MFJ; then Single\nRoll decedent T to survivor T\nB ← B + (C − B)/2\nFreeze federal DSUE\nKeep larger SS benefit', 'blue',21),
 node('heirs',820,155,350,245,'Heirs • years 1–10',
      'Two equal heirs; fixed status\nT: post-RBD annual minima\nEven or RMD/lump schedule\nRoth: all out in year 10\nG/GB: taxable assets + gifts', 'blue',21),
 node('terminal',1210,155,350,245,'Terminal • d + 10',
      'T and R fully distributed\nAll G sold; gains realized\nIncome tax + IRMAA settled\nJ = G_H / 1.025^(H−2025)\nCombined heirs; same date\nwithin each case', 'gray',21),
 node('estate',40,495,740,320,'At final death • estate funding and §691(c)',
      'Estate E = T + R + C + P; taxable gifts added to federal base\nFederal: 40% above projected exclusion + frozen DSUE\nMA: table/credit; NY: exclusion + 105% cliff; PA: 4.5%\nPA also adds current death-year gifts above $3k per child\nFund estate tax from C + P; reject a liquidity shortfall\nP liquidated; remaining C gets full step-up (B = C)\nIRD pool = max(0, federal estate tax − tax without T)\nHeir deduction = remaining pool × wₖ / grown T', 'blue',22),
 node('tax',820,495,740,320,'Tax dependencies • income, gains and Medicare',
      'Federal ordinary brackets + 0/15/20% stacked gains\nSenior deductions; NY recapture/pension exclusions\nMA flat + surtax; PA eligible owner IRA income exempt\nIRMAA: step tiers; 2-year MAGI/status history; age ≥ 65\nHeirs pay 2 × [tax(base + inherited income/gains) − tax(base)]\n§691(c): itemized alternative, with modeled §68 limit\nOnly sale gains taxed; appreciation-only portfolio assumed\nSS taxation and NIIT excluded; future indexing is projected', 'blue',22),
 ],
 edges=[edge('original','survivor',[(390,275),(430,275)]),edge('survivor','heirs',[(780,275),(820,275)]),edge('heirs','terminal',[(1170,275),(1210,275)]),
 edge('survivor','estate',[(605,400),(605,495)],'Final death',(620,436)),edge('estate','heirs',[(780,570),(800,570),(800,435),(995,435),(995,400)],'Net estate',(920,443)),
 edge('tax','heirs',[(1100,495),(1100,400)])],
 footer='C skips the spousal stage. Paid-gift-tax estates rejected. No traditional IRA basis step-up. Source: simulate; Taxes; ExtendedTaxes.'),
]

def rgb(c):return RGBColor.from_string(c.lstrip('#'))

def text_ppt(slide,x,y,w,h,text,size=23,bold=False,color=INK):
    sh=slide.shapes.add_textbox(Inches(x/100), Inches(y/100), Inches(w/100), Inches(h/100))
    tf=sh.text_frame;tf.word_wrap=False
    tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
    for j,line in enumerate(text.splitlines()):
        p=tf.paragraphs[0] if j==0 else tf.add_paragraph();p.text=line
        p.font.name='DejaVu Sans';p.font.size=Pt(size*.72);p.font.bold=bold;p.font.color.rgb=rgb(color)
        p.space_before=Pt(0);p.space_after=Pt(0);p.line_spacing=Pt(size*.72*1.3)
    return sh

def render(scene, prs):
    slide=prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid();slide.background.fill.fore_color.rgb=rgb('#ffffff')
    fig=plt.figure(figsize=(16,9),dpi=100,facecolor='white')
    ax=fig.add_axes([0,0,1,1]);ax.set_xlim(0,1600);ax.set_ylim(900,0);ax.axis('off')
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900">',
         '<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#536b7c"/></marker></defs>',
         '<rect width="1600" height="900" fill="white"/>']
    text_boxes=[]
    def txt(x,y,w,h,t,size=23,bold=False,color=INK):
        a=ax.text(x,y,t,fontsize=size*.72,color=color,weight='bold' if bold else 'normal',va='top',linespacing=1.3,fontfamily='DejaVu Sans')
        text_boxes.append((a,(x,y,w,h),t))
        text_ppt(slide,x,y,w,h,t,size,bold,color)
        svg.append(f'<text x="{x}" y="{y}" font-family="DejaVu Sans, Arial, sans-serif" font-size="{size}" font-weight="{"bold" if bold else "normal"}" fill="{color}">')
        for i,line in enumerate(t.splitlines()):svg.append(f'<tspan x="{x}" y="{y+size*.82+i*size*1.3}">{escape(line)}</tspan>')
        svg.append('</text>')
    txt(40,28,1520,50,scene['title'],38,True,NAVY)
    txt(40,89,1520,34,scene['subtitle'],23,False,'#536b7c')
    for n in scene['nodes']:
        x,y,w,h=[n[k] for k in ('x','y','w','h')];fill,stroke=COLORS[n['kind']]
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0,rounding_size=12',facecolor=fill,edgecolor=stroke,linewidth=1.5))
        sh=slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,Inches(x/100),Inches(y/100),Inches(w/100),Inches(h/100))
        sh.fill.solid();sh.fill.fore_color.rgb=rgb(fill);sh.line.color.rgb=rgb(stroke);sh.line.width=Pt(1.2)
        sh.adjustments[0]=.05
        svg.append(f'<rect id="{n["id"]}" x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
        txt(x+18,y+17,w-36,39,n['title'],23 if w < 800 else 25,True,NAVY)
        txt(x+18,y+64,w-36,h-75,n['body'],n['size'])
    for e in scene['edges']:
        pts=e['pts']
        for j,(a,b) in enumerate(zip(pts,pts[1:])):
            if j==len(pts)-2:ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=15,linewidth=1.7,color='#536b7c'))
            else:ax.plot([a[0],b[0]],[a[1],b[1]],color='#536b7c',linewidth=1.7)
            con=slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Inches(a[0]/100),Inches(a[1]/100),Inches(b[0]/100),Inches(b[1]/100))
            con.line.color.rgb=rgb('#536b7c');con.line.width=Pt(1.4)
            if j==len(pts)-2:
                tail=OxmlElement('a:tailEnd');tail.set('type','triangle');con.line._get_or_add_ln().append(tail)
        svg.append('<polyline points="'+' '.join(f'{x},{y}' for x,y in pts)+'" fill="none" stroke="#536b7c" stroke-width="2" marker-end="url(#arr)"/>')
        if e['label']:
            x,y=e['pos'];txt(x,y,330,32,e['label'],20,False,'#536b7c')
    txt(40,863,1520,30,scene['footer'],19,False,'#536b7c')
    svg.append('</svg>');(OUT/(scene['name']+'.svg')).write_text('\n'.join(svg))
    fig.canvas.draw();ren=fig.canvas.get_renderer()
    failures=[]
    for a,(x,y,w,h),t in text_boxes:
        bb=a.get_window_extent(ren)
        if bb.width>w+3 or bb.height>h+3:failures.append({'text':t,'width':round(bb.width,1),'allowed_width':w,'height':round(bb.height,1),'allowed_height':h})
    fig.savefig(OUT/(scene['name']+'.png'),dpi=240,facecolor='white')
    plt.close(fig)
    # Same nodes and logical dependencies; exported SVG/PPT use the manual slide layout.
    m=['---','config:','  theme: base','  themeVariables:','    background: "#ffffff"','    primaryTextColor: "#153654"','    fontFamily: Arial','---','flowchart LR']
    for n in scene['nodes']:
        s=(n['title']+'\n'+n['body']).replace('&','&amp;').replace('"','&quot;').replace('\n','<br/>')
        m.append(f'    {n["id"]}["{s}"]:::{n["kind"]}')
    for e in scene['edges']:
        m.append(f'    {e["a"]} -->'+(f'|"{e["label"]}"|' if e['label'] else '')+' '+e['b'])
    for kind,(fill,stroke) in COLORS.items():m.append(f'    classDef {kind} fill:{fill},stroke:{stroke},color:#153654,stroke-width:2px;')
    (OUT/(scene['name']+'.mmd')).write_text('\n'.join(m)+'\n')
    speaker_notes = {
        'A': 'The control is a policy, not a free vector of annual dollar amounts. Bracket filling and the gift fraction generate transactions; the simulator determines funding and feasibility. Rank combined heir wealth after full terminal taxable liquidation and both IRA distributions, deflated through every year beginning in 2026. The objective excludes no modeled terminal income tax but reserves no IRMAA after the horizon. The feasible set shown is tested policies, not a continuous global optimization problem.',
        'B': 'Growth occurs before all year-end flows. RMDs use opening balances. Owner tax and funding are coupled through scalar root finding. After settlement, the engine processes first-death rollover or final estate taxes, creates the IRD pool, checks estate liquidity, and transfers property into taxable cash with stepped-up basis. Heirs begin the following calendar year; inherited taxable cash grows before the one-time transfer to their account. Family conservation is checked each year.',
        'C': 'For each case there are exactly 46 initial parameter tuples. The grid selects one leader per strategy. Only conversion receives annual refinement, and its heir pattern stays fixed. The mutable skip condition allows four or five trials per year. Improvements must exceed one cent in real wealth. All successful trial ledgers are kept in candidates. SciPy brentq solves funding and bracket roots; no SciPy strategy minimizer, DP, MIP or historical LP is used.',
        'D': 'Traditional distributions and conversions generate ordinary income; qualified Roth distributions do not. Taxable investments carry proportional basis until sale and receive modeled death step-up. First-death transfer assumes full spousal inheritance and federal portability. Estate taxes must be funded from taxable cash and other property. IRD deduction is an itemized alternative, not an addition to the standard deduction. Tax law projections and exclusions, including SS taxation and NIIT, are documented assumptions rather than a complete tax return model.'
    }
    slide.notes_slide.notes_text_frame.text = scene['title']+'\n'+speaker_notes[scene['name'][0]]+'\nSources and equations: technical_notes.md and source_map.json. '+scene['footer']
    return failures

def main():
    prs=Presentation();prs.slide_width=Inches(16);prs.slide_height=Inches(9)
    problems={s['name']:render(s,prs) for s in SLIDES}
    prs.save(OUT/'technical_architecture.pptx')
    files=['src/rothopt/engine_extended.py','src/rothopt/tax_extended.py','src/rothopt/tax_v2.py','src/rothopt/scope_v2.py',
           'scripts/run_twelve_cases.py','scripts/checkpoint2_sensitivity.py','docs/model.md','docs/extension_assumptions.md',
           'reports/checkpoint2/comparison.csv','reports/checkpoint2/verification.json','data/ProjectC_Scope_and_Sample_Data_v2.xlsx']
    evidence={'sources_sha256':{p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in files},
              'model_or_search_executed':False,'slides':4,'png_dimensions':[3840,2160],
              'text_fit_problems':problems,'pptx_contains_raster_images':False}
    (OUT/'build_checks.json').write_text(json.dumps(evidence,indent=2)+'\n')
    print(json.dumps(problems,indent=2))

if __name__=='__main__':main()
