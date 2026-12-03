"""where&why | stage 08 preliminary demonstrator, QGIS console.
Read integrated library + explicit JSON. New scenario GPKG, no source changes.
No external packages; intentionally supports only declared v1 function/null policies.
"""
from pathlib import Path
from contextlib import closing
import json, csv, math, re, sqlite3, hashlib, shutil, tempfile, runpy

def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def number(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def weights(items):
    need(bool(items) and all(number(i['weight']) and i['weight']>0 for i in items),'Invalid weights')
    need(abs(sum(i['weight'] for i in items)-1)<1e-9,'Weights must sum to 1')
def ident(x):return isinstance(x,str) and re.fullmatch(r'[a-z][a-z0-9_]{0,49}',x) is not None

def preference(value,fn):
    if value is None:return None
    need(number(value),'Invalid raw value')
    t=fn['type'];a=fn['low'];b=fn['high'];need(number(a) and number(b) and a<b,'Invalid breakpoints')
    u=max(0.,min(1.,(value-a)/(b-a)))
    if t=='increasing_saturation':return u
    if t=='decreasing_saturation':return 1-u
    raise RuntimeError('Unsupported preference function '+str(t))

def validate(cfg,catalog,columns):
    need(cfg['schema_version']==1 and cfg['modality']=='A' and isinstance(cfg['study_area'],str) and bool(cfg['study_area']),'Only modality A schema v1 supported')
    need(type(cfg['resolution_m']) is int and cfg['resolution_m']>0 and ident(cfg['briefing_id']),'Invalid resolution or briefing ID')
    a=cfg['audiences'];c=cfg['contact_criteria'];weights(a);weights(c)
    need(len({p['id'] for p in a})==len(a) and all(ident(p['id']) for p in a),'Invalid profile IDs')
    for p in a:weights(p['criteria'])
    crit=[x for p in a for x in p['criteria']]+c
    need(len({x['indicator'] for x in crit})==len(crit),'Repeated indicator; avoid implicit double weighting in v1')
    for x in crit:
        k=x['indicator'];need(k in catalog and k in columns,'Indicator missing from catalogue or layer: '+k)
        need(x['null_policy']=='unscored','Only strict unscored null policy implemented')
        preference(0.,x['function'])
    scenarios=cfg['scenarios'];need(len(scenarios)>0 and len({s['id'] for s in scenarios})==len(scenarios),'Duplicate/empty scenarios')
    for s in scenarios:
        need(ident(s['id']) and all(number(s[k]) and s[k]>0 for k in ('audience_weight','contact_weight')) and abs(s['audience_weight']+s['contact_weight']-1)<1e-9,'Invalid scenario weights')
    site=cfg['site_feasibility'];need(site['status']=='not_assessed' and site['hard_constraints']==[],'Hard constraints and verified feasibility not yet implemented; no silent ignoring')
    need(set(site['diagnostic_fields'])<=set(columns),'Missing diagnostic fields')
    return crit

def strict_sum(terms):return None if any(v is None for v,w in terms) else sum(v*w for v,w in terms)

def evaluate(row,cfg):
    result={}
    def group(criteria):
        terms=[]
        for c in criteria:
            k=c['indicator'];v=row[k];u=preference(v,c['function']);result['raw_'+k]=v;result['u_'+k]=u;terms.append((u,c['weight']))
        return strict_sum(terms)
    profiles=[]
    for p in cfg['audiences']:
        u=group(p['criteria']);result['aud_'+p['id']]=u;profiles.append((u,p['weight']))
    a=strict_sum(profiles);c=group(cfg['contact_criteria']);result['audience_fit']=a;result['contact_opportunity']=c
    for s in cfg['scenarios']:
        x,y=s['audience_weight'],s['contact_weight'];result['audcon_'+s['id']]=None if a is None else a*x;result['ctccon_'+s['id']]=None if c is None else c*y;result['score_'+s['id']]=strict_sum([(a,x),(c,y)])
    result['score_status']='scored' if a is not None and c is not None else 'unscored_missing_criterion'
    result['site_feasibility']='not_assessed'
    return result

def publish_gpkg(source, destination):
    """Destination must be reserved exclusively and closed before this call.
    SQLite backup captures committed WAL contents as well as the main file.
    """
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro', uri=True)) as inp:
        with closing(sqlite3.connect(str(destination))) as out:
            inp.backup(out)
            need(out.execute('PRAGMA quick_check').fetchall()==[('ok',)],
                 'Published GeoPackage failed SQLite quick_check: '+str(destination))

def main(root=None,config=None):
    from qgis.core import QgsProject,QgsVectorLayer,QgsFeature,QgsField,QgsGeometry,QgsVectorFileWriter,NULL
    from qgis.PyQt.QtCore import QVariant
    project=QgsProject.instance();need(bool(project.fileName()),'Save project first');actual=Path(project.fileName()).resolve().parent.parent
    if config is None:
        runpy.run_path(str(actual/'07_scripts'/'wherewhy_workspace_v01.py'),init_globals={'WW_LIBRARY_MODE':True})['main']('publish');return
    root=Path(root).resolve();need(root==actual,'Active project mismatch');config=Path(config).resolve()
    store=runpy.run_path(str(root/'07_scripts/campaign_store_v01.py'))
    print('START: where&why territorial assessment v01',flush=True)
    print('CONFIG: '+str(config), flush=True)
    raw=config.read_bytes();cfg=json.loads(raw.decode('utf-8-sig'));need(cfg.get('status')!='exploratory_variant_not_recommendation' and not cfg.get('exploration_provenance'),'Explorations are verified in the explorer, not published as reference');digest=hashlib.sha256(raw).hexdigest();res=cfg['resolution_m'];bid=cfg['briefing_id'];need(ident(bid),'Invalid briefing ID')
    managed=store['managed_config'](root,config,cfg);need(managed or config.parent==root/'05_scenarios','Not an eligible expert configuration')
    paths=store['paths'](root,cfg,managed)
    if managed:
        need(cfg.get('explorer_policy') is not None,'Missing expert interaction policy')
        need(not any(store['paths'](root,cfg,False)[k].exists() for k in ('manifest','assessment','qa')),'Identity conflicts with legacy publication')
        runpy.run_path(str(root/'07_scripts/explore_assessment_weights_v02.py'),init_globals={'WW_LIBRARY_MODE':True})['policy_groups'](cfg,cfg['explorer_policy'],True)
    contract=runpy.run_path(str(root/'07_scripts'/'territory_profile_v01.py'))['select_grid'](root,cfg);src=contract['library'];cat=contract['catalogue'];grid=contract['grid']
    with cat.open(encoding='utf-8-sig',newline='') as f:catalog={r['indicator_id']:r for r in csv.DictReader(f)}
    layer=QgsVectorLayer(f'{src}|layername={grid["layer"]}','library','ogr');need(layer.isValid() and layer.crs().authid()==grid['crs'],'Invalid integrated library')
    columns=layer.fields().names();crit=validate(cfg,catalog,columns);need(layer.featureCount()==grid['cell_count'],'Unexpected input count')
    dest=paths['assessment'];qa=paths['qa'];manifest=paths['manifest']
    need(not any(p.exists() for p in (dest,qa,manifest)),'Outputs already exist; no overwrite. Use a new briefing ID or preserve outputs.')
    name=f'assessment_{bid}_{res}m';out=QgsVectorLayer('MultiPolygon?crs='+grid['crs'],name,'memory');provider=out.dataProvider();diag=cfg['site_feasibility']['diagnostic_fields'];ids=['grid_id','grid_area_m2']+diag
    need(len(set(ids))==len(ids),'Duplicate output metadata')
    def val(v):return None if v is None or v == NULL else v
    dummy={c['indicator']:0. for c in crit};fields=list(evaluate(dummy,cfg));need(not set(ids)&set(fields),'Output name collision')
    allfields=[layer.fields().field(k) for k in ids]+[QgsField(k,QVariant.String,len=40) if k in ('score_status','site_feasibility') else QgsField(k,QVariant.Double) for k in fields]
    need(provider.addAttributes(allfields),'Cannot create output fields');out.updateFields()
    rows=[];seen=set();scores={s['id']:[] for s in cfg['scenarios']};unscored=0
    for ft in layer.getFeatures():
        gid=str(ft['grid_id']);need(gid not in seen,'Duplicate key '+gid);seen.add(gid);result=evaluate({x['indicator']:val(ft[x['indicator']]) for x in crit},cfg)
        for s in scores:
            v=result['score_'+s]
            if v is not None:need(0<=v<=1.000000001,'Score out of range');scores[s].append(v)
        unscored+=result['score_status']!='scored';f=QgsFeature(out.fields());g=QgsGeometry(ft.geometry());g.convertToMultiType();f.setGeometry(g);f.setAttributes([val(ft[k]) for k in ids]+[result[k] for k in fields]);rows.append(f)
    ok,_=provider.addFeatures(rows);need(ok and out.featureCount()==len(seen)==layer.featureCount(),'Output mismatch');out.updateExtents()
    with tempfile.TemporaryDirectory(prefix='ww_assessment_',dir=str(dest.parent),ignore_cleanup_errors=True) as t:
        t=Path(t);gp=t/dest.name;opt=QgsVectorFileWriter.SaveVectorOptions();opt.driverName='GPKG';opt.fileEncoding='UTF-8';opt.layerName=name
        r=QgsVectorFileWriter.writeAsVectorFormatV3(out,str(gp),project.transformContext(),opt);need(r[0]==QgsVectorFileWriter.NoError,'Write failed '+str(r))
        with closing(sqlite3.connect(gp.as_uri()+'?mode=ro',uri=True)) as db:need(db.execute(f'SELECT count(*),count(DISTINCT grid_id) FROM "{name}"').fetchone()==(len(seen),len(seen)),'Persisted output mismatch')
        with (t/qa.name).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(['scenario','scored_n','unscored_n','min','mean','max']);
            for k,v in scores.items():w.writerow([k,len(v),unscored,min(v) if v else None,sum(v)/len(v) if v else None,max(v) if v else None])
        (t/manifest.name).write_text(json.dumps({'config_sha256':digest,'configuration':cfg,'input_layer':grid['layer'],'territory_profile':contract['profile_path'],'territory_profile_sha256':contract['profile_sha256'],'input_grid_content_sha256':grid['content_sha256'],'input_library':src.relative_to(root).as_posix(),'engine_script_sha256':hashlib.sha256((root/'07_scripts'/'run_territorial_assessment_v01.py').read_bytes()).hexdigest(),'indicator_catalogue':cat.name,'output_layer':name,'site_feasibility':'not_assessed','engine_version':1, 'configuration_path':config.relative_to(root).as_posix(), 'storage_layout':'managed_campaign_v1' if managed else 'legacy_flat', 'published_at_utc':__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat()},indent=2,ensure_ascii=False),encoding='utf-8')
        made=[]
        try:
            for p in (dest,qa,manifest):
                with p.open('xb') as f:
                    made.append(p)
                    if p != dest:
                        with (t/p.name).open('rb') as inp:shutil.copyfileobj(inp,f)
                if p == dest:
                    publish_gpkg(gp,p)
        except Exception:
            for p in made:p.unlink(missing_ok=True)
            raise
    if t.exists():print('WARNING: temporary directory retained by Windows; remove after closing QGIS: '+str(t),flush=True)
    return_path=manifest
    print(f'SUCCESS: {name}; {len(seen)} cells; {unscored} unscored; site feasibility NOT assessed.',flush=True)
    return return_path

if not globals().get('WW_LIBRARY_MODE',False):main()
