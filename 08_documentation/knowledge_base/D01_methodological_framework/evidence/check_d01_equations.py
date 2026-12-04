import runpy, pathlib, csv, json, copy, math
import argparse
parser=argparse.ArgumentParser(description='Documentation-only checks of final pure evaluator; no spatial operations')
parser.add_argument('project_root', type=pathlib.Path)
parser.add_argument('output_csv', type=pathlib.Path)
args=parser.parse_args()
root=args.project_root.resolve()
output=args.output_csv.resolve()
if output.exists(): raise FileExistsError(output)
output.parent.mkdir(parents=True,exist_ok=True)
e=runpy.run_path(str(root/'07_scripts/run_territorial_assessment_v01.py'),init_globals={'WW_LIBRARY_MODE':True})
fn=e['preference']; ev=e['evaluate']; validate=e['validate']
cfg=json.loads((root/'05_scenarios/briefing_demo_01_v01_125m.json').read_text())
with (root/'08_documentation/indicator_catalogue_v01.csv').open(encoding='utf-8-sig') as f: cat={r['indicator_id']:r for r in csv.DictReader(f)}
cols=set(cat)|set(cfg['site_feasibility']['diagnostic_fields'])
row=dict(zip(['pop_15_24_density_km2','pop_25_64_density_km2','poi_f_food_service_pt_r600_n','tr_f_public_transport_pt_r600_n'],[970,5087,193,29]))
checks=[]
def check(name,expected,func):
 try:
  observed=func(); ok=observed==expected if not isinstance(expected,float) else math.isclose(observed,expected,abs_tol=1e-12)
 except Exception as ex: observed=f'{type(ex).__name__}: {ex}';ok=False
 checks.append(dict(check_id=f'D01-MATH-{len(checks)+1:02}',check=name,expected=str(expected),observed=str(observed),status='PASS' if ok else 'FAIL'))
def reject(f):
 try: f()
 except RuntimeError as err:return str(err)
 return 'NOT REJECTED'
for t,expected in [('increasing_saturation',[0,0,.5,1,1]),('decreasing_saturation',[1,1,.5,0,0])]:
 check(t,expected,lambda t=t:[fn(x,dict(type=t,low=100,high=600)) for x in [0,100,350,600,700]])
check('Reversed breakpoints','Invalid breakpoints',lambda:reject(lambda:fn(1,dict(type='increasing_saturation',low=2,high=1))))
check('Nonfinite input','Invalid raw value',lambda:reject(lambda:fn(float('nan'),dict(type='increasing_saturation',low=0,high=1))))
check('Null input',None,lambda:fn(None,dict(type='increasing_saturation',low=0,high=1)))
check('Actual demo catalogue validation',4,lambda:len(validate(cfg,cat,cols)))
r=ev(row,cfg)
for k,v in [('audience_fit',.5),('contact_opportunity',.75),('score_audience_priority',.5875),('score_contact_priority',.6625)]:check(k,v,lambda k=k:r[k])
for s in cfg['scenarios']:
 k=s['id'];check('Stored dimension contributions sum: '+k,r['score_'+k],lambda k=k:r['audcon_'+k]+r['ctccon_'+k])
rnull=ev({**row,'tr_f_public_transport_pt_r600_n':None},cfg)
check('Missing contact criterion',[.5,None,None,None,'unscored_missing_criterion'],lambda:[rnull[k] for k in ['audience_fit','contact_opportunity','score_audience_priority','score_contact_priority','score_status']])
rzero=ev({**row,'tr_f_public_transport_pt_r600_n':0},cfg)
check('Valid zero contact criterion',[.5,.5,.5,'scored'],lambda:[rzero[k] for k in ['contact_opportunity','score_audience_priority','score_contact_priority','score_status']])
for name,modify,msg in [('Duplicate criterion',lambda c:c['contact_criteria'][0].update(indicator=c['audiences'][0]['criteria'][0]['indicator']),'Repeated indicator; avoid implicit double weighting in v1'),('Non-normalized weights',lambda c:c['audiences'][0].update(weight=.8),'Weights must sum to 1'),('Modality B',lambda c:c.update(modality='B'),'Only modality A schema v1 supported'),('Hard constraint',lambda c:c['site_feasibility']['hard_constraints'].append({'test':True}),'Hard constraints and verified feasibility not yet implemented; no silent ignoring')]:
 c=copy.deepcopy(cfg);modify(c);check(name,msg,lambda:reject(lambda:validate(c,cat,cols)))
with output.open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=checks[0]);w.writeheader();w.writerows(checks)
print(len(checks),sum(c['status']=='PASS' for c in checks));print([c for c in checks if c['status']!='PASS'])
