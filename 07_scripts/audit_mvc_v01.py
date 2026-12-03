"""where&why MVC 0.1 candidate audit. Read-only SQLite inputs; writes one JSON report.
QGIS console: open and run with saved main project. CLI: python audit_mvc_v01.py ROOT
Does not freeze, migrate, repair or replace any data. Demo-specific checks.
"""
from pathlib import Path
from contextlib import closing
from datetime import datetime, timezone
from collections import Counter, defaultdict
import csv, json, math, sqlite3, hashlib, sys, platform, re, runpy

BLOCKS={'residential':14,'functional_presence':167,'functional_occupation':36,'functional_proximity':75,'mobility_structure':12,'mobility_accessibility':9,'territorial_morphology':24}
FIELDS=['pop_15_24_density_km2','pop_25_64_density_km2','poi_f_food_service_pt_r600_n','tr_f_public_transport_pt_r600_n']
SIDS=['audience_priority','contact_priority']
BASE=['grid_id','grid_area_m2','coverage_ratio']
AGES=['0_14','15_24','25_64','65_mais']

def need(ok,msg):
    if not ok: raise ValueError(msg)
def readcsv(p):
    with p.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
def readjson(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def q(s): return '"'+s.replace('"','""')+'"'
def connect(p):
    need(p.is_file(),f'Missing file: {p}')
    db=sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
    return db

def same(a,b):
    if isinstance(a,(int,float)) and isinstance(b,(int,float)):
        return math.isfinite(a) and math.isfinite(b) and math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-8)
    return a==b

def rows(db,t,fields,expected=None):
    cols=[x[1] for x in db.execute('PRAGMA table_info('+q(t)+')')]; lookup={k.strip():k for k in cols}
    need(len(lookup)==len(cols) and set(fields)<=lookup.keys(),f'{t}: missing or ambiguous fields {set(fields)-lookup.keys()}')
    rs=db.execute('SELECT '+','.join(q(lookup[k])+' AS '+q(k) for k in fields)+' FROM '+q(t)).fetchall()
    result={r[fields[0]]:dict(r) for r in rs};need(len(result)==len(rs),t+': duplicate key')
    if expected is not None:need(len(rs)==expected,f'{t}: {len(rs)} instead of {expected}')
    return result

def spatial(db,t):
    g=db.execute('SELECT column_name,srs_id FROM gpkg_geometry_columns WHERE table_name=?',(t,)).fetchone()
    need(g and g[1]==3763,t+': unexpected CRS/geometry metadata')
    need(db.execute('SELECT count(*) FROM '+q(t)+' WHERE '+q(g[0])+' IS NULL').fetchone()[0]==0,t+': NULL geometry')

def top(v,n):return set(sorted(v,key=lambda k:(-v[k],k))[:n])
def close_enough(a,b,msg):need(same(a,b),msg+f' ({a!r} vs {b!r})')

def audit(root,environment):
    checks=[];details={};root=root.resolve();doc=root/'08_documentation';models=root/'04_models';scen=root/'05_scenarios';ind=root/'03_indicators'
    def run(name,fn,level='FAIL'):
        try: d=fn();checks.append({'check':name,'status':'PASS','detail':d});print('PASS: '+name,flush=True);return d
        except Exception as e:checks.append({'check':name,'status':level,'detail':str(e)});print(level+': '+name+' — '+str(e),flush=True);return None
    def exists(rel):
        p=root/rel;need(p.is_file(),str(rel)+' missing');return str(rel)
    def catalog_check():
        cat=readcsv(doc/'indicator_catalogue_v01.csv');need(len(cat)==337 and len({v['indicator_id'] for v in cat})==337,'Expected 337 unique catalogue IDs')
        need(dict(Counter(v['source_block'] for v in cat))==BLOCKS,'Unexpected source-block counts')
        stat=readcsv(doc/'indicator_statistics_v01.csv');need(len(stat)==674 and {(int(v['resolution_m']),v['indicator_id']) for v in stat}=={(r,v['indicator_id']) for r in (125,250) for v in cat},'Statistics keys mismatch')
        for v in stat:need(int(v['valid_n'])+int(v['null_n'])=={125:6648,250:1728}[int(v['resolution_m'])],'Statistics count mismatch')
        return {'indicators':337,'statistics_rows':674,'blocks':BLOCKS}
    catok=run('catalogue and statistics',catalog_check)
    def integrity(p):
        with closing(connect(p)) as db:need([tuple(v) for v in db.execute('PRAGMA quick_check')]==[('ok',)],'SQLite quick_check failed')
        return p.name
    for p in (ind/'ww_lisboa_indicators.gpkg',ind/'ww_lisboa_indicator_library.gpkg'):
        run('integrity '+p.name,lambda p=p:integrity(p))
    for r,n in [(250,1728),(125,6648)]:
        tag=f'demo_01_v01_{r}m'; t=f'indicator_library_grid_{r}m_v01'; gp=models/f'territorial_assessment_{tag}.gpkg'; vp=models/f'validation_{tag}.gpkg'; mp=models/f'manifest_{tag}.json'; cp=scen/('briefing_demo_01_v01.json' if r==250 else 'briefing_demo_01_v01_125m.json'); pp=scen/'interaction_policy_demo_01_v01.json'
        def libcheck():
            cat=readcsv(doc/'indicator_catalogue_v01.csv');need(len(cat)==337,'Catalogue incomplete');ids=[v['indicator_id'] for v in cat]
            with closing(connect(ind/'ww_lisboa_indicator_library.gpkg')) as db,closing(connect(ind/'ww_lisboa_indicators.gpkg')) as src:
                spatial(db,t);lib=rows(db,t,BASE+ids,n);need(all(re.fullmatch(fr'g{r}_-?\d+_-?\d+',k) for k in lib),'Invalid grid ID')
                for block,count in BLOCKS.items():
                    fs=[v['indicator_id'] for v in cat if v['source_block']==block];need(len(fs)==count,'Catalogue block mismatch')
                    st=f'{block}_grid_{r}m_v01';spatial(src,st);orig=rows(src,st,BASE+fs,n);need(orig.keys()==lib.keys(),st+': key mismatch')
                    for k,v in orig.items():
                        need(abs(v['grid_area_m2']-lib[k]['grid_area_m2'])<=max(.001,lib[k]['grid_area_m2']*1e-7),f'{st} {k} area mismatch')
                        need(abs(v['coverage_ratio']-lib[k]['coverage_ratio'])<=1e-7,f'{st} {k} coverage mismatch')
                        for f in fs:close_enough(v[f],lib[k][f],f'{st} {k} {f}')
                pop=sum(v['pop_est'] for v in lib.values());need(abs(pop-545796)<.01,'Population total mismatch')
                for age,expected in zip(AGES,[71220,55069,291739,127768]):need(abs(sum(v[f'pop_{age}_est'] for v in lib.values())-expected)<.01,'Age total mismatch: '+age)
                for k,v in lib.items():need(v['grid_area_m2']>0 and abs(v['coverage_ratio']-v['grid_area_m2']/r**2)<1e-6,'Area metadata mismatch '+k)
            return {'cells':n,'matched_indicator_values':337*n,'population':pop}
        run(f'{r}m library versus seven source blocks',libcheck)
        run(f'{r}m assessment integrity',lambda:integrity(gp));run(f'{r}m validation integrity',lambda:integrity(vp))
        def assessment():
            m=readjson(mp);cfg=m['configuration'];need(cfg==readjson(cp) and m['config_sha256']==digest(cp),'Default JSON differs from published manifest (content or bytes)')
            need(cfg['resolution_m']==r and m['input_layer']==t and m['output_layer']=='assessment_'+tag,'Manifest layer mismatch')
            aud=cfg['audiences'];co=cfg['contact_criteria'];crit=[p['criteria'][0] for p in aud]+co;need([x['indicator'] for x in crit]==FIELDS and all(len(p['criteria'])==1 and p['criteria'][0]['weight']==1 for p in aud),'Unexpected demo structure')
            need(all(x['function']['type']=='increasing_saturation' and x['function']['low']==0 and x['function']['high']>0 for x in crit),'Unexpected function')
            need([s['id'] for s in cfg['scenarios']]==SIDS,'Unexpected scenarios')
            with closing(connect(ind/'ww_lisboa_indicator_library.gpkg')) as db,closing(connect(gp)) as a:
                lib=rows(db,t,['grid_id','grid_area_m2','pop_density_km2']+FIELDS,n);at=m['output_layer'];spatial(a,at)
                ar=rows(a,at,['grid_id','grid_area_m2','score_status','site_feasibility','audience_fit','contact_opportunity']+['raw_'+f for f in FIELDS]+['u_'+f for f in FIELDS]+['score_'+s for s in SIDS],n)
            need(lib.keys()==ar.keys(),'Assessment/library keys differ');scored={};scores={s:{} for s in SIDS}
            for k,v in ar.items():
                close_enough(v['grid_area_m2'],lib[k]['grid_area_m2'],k+' area');need(v['site_feasibility']=='not_assessed','Unexpected feasibility');raw=[lib[k][f] for f in FIELDS]
                for f,x,c in zip(FIELDS,raw,crit):
                    close_enough(v['raw_'+f],x,k+' raw '+f);u=None if x is None else min(1,max(0,x/c['function']['high']));close_enough(v['u_'+f],u,k+' utility '+f)
                u=[v['u_'+f] for f in FIELDS];af=None if None in u[:2] else sum(p['weight']*x for p,x in zip(aud,u[:2]));ct=None if None in u[2:] else sum(p['weight']*x for p,x in zip(co,u[2:]));close_enough(v['audience_fit'],af,k+' AF');close_enough(v['contact_opportunity'],ct,k+' CO')
                good=af is not None and ct is not None;need(v['score_status']==('scored' if good else 'unscored_missing_criterion'),k+' score status')
                for s in cfg['scenarios']:
                    score=af*s['audience_weight']+ct*s['contact_weight'] if good else None;close_enough(v['score_'+s['id']],score,k+' score');
                    if good:scores[s['id']][k]=score
                if good:scored[k]=v
            need(scored,'No scored cells');qa=readcsv(doc/f'qa_assessment_{tag}.csv');need(len(qa)==2 and {v['scenario'] for v in qa}==set(SIDS),'Assessment QA rows')
            for v in qa:
                x=list(scores[v['scenario']].values());need(int(v['scored_n'])==len(x) and int(v['unscored_n'])==n-len(x),'QA count mismatch');
                for f,y in [('min',min(x)),('mean',sum(x)/len(x)),('max',max(x))]:close_enough(float(v[f]),y,'QA '+f)
            details[r]=(lib,ar,scored,scores,cfg)
            return {'cells':n,'scored':len(scored),'configuration_sha256':digest(cp)}
        aok=run(f'{r}m published assessment reproduction',assessment)
        def validation():
            need(r in details,'Assessment audit must pass first');lib,ar,scored,scores,cfg=details[r];vm=readjson(doc/f'validation_manifest_{tag}.json');need(vm['assessment_manifest_sha256']==digest(mp) and vm['policy']==readjson(pp),'Validation manifest/policy mismatch');need(vm['top_fraction']==.1 and vm['threshold_factors']==[.8,1.2] and vm['scored_n']==len(scored) and vm['unscored_n']==n-len(scored),'Validation manifest counts/parameters')
            # Use the validator's complement arithmetic for ranking: ties can be sensitive to floating-point rounding.
            p=cfg['audiences'][0]['weight']; c=cfg['contact_criteria'][0]['weight']; h=[a['criteria'][0]['function']['high'] for a in cfg['audiences']]+[x['function']['high'] for x in cfg['contact_criteria']]
            u={k:[min(lib[k][f]/hi,1) for f,hi in zip(FIELDS,h)] for k in scored}
            def vscore(k,a):
                v=u[k];return a*(p*v[0]+(1-p)*v[1])+(1-a)*(c*v[2]+(1-c)*v[3])
            scores={s['id']:{k:vscore(k,s['audience_weight']) for k in scored} for s in cfg['scenarios']}
            count=math.ceil(.1*len(scored));bases=[{k:lib[k]['pop_density_km2'] for k in scored},{k:lib[k][FIELDS[0]] for k in scored},{k:vscore(k,0) for k in scored}];bt=[top(v,count) for v in bases];bc=readcsv(doc/f'baseline_comparison_{tag}.csv');sens=readcsv(doc/f'sensitivity_{tag}.csv');zc=readcsv(doc/f'priority_zones_{tag}.csv');need(len(bc)==6 and len(sens)==86,'Unexpected baseline/sensitivity row count');report={}
            with closing(connect(vp)) as db:
                for sid in SIDS:
                    rt='robustness_'+sid;zt='zones_'+sid;spatial(db,rt);spatial(db,zt);flags=['baseline_population_top10','baseline_target_top10','baseline_contact_top10'];rr=rows(db,rt,['grid_id','default_score','top10','weight_frequency','threshold_frequency','zone_id']+flags,n);need(rr.keys()==lib.keys(),'Robustness keys mismatch');target=top(scores[sid],count);groups=defaultdict(list)
                    for k,v in rr.items():
                        if k not in scored:need(all(v[f] is None for f in ['default_score','top10','weight_frequency','threshold_frequency','zone_id']+flags),'Unscored robustness values');continue
                        close_enough(v['default_score'],scores[sid][k],k+' default score');need(v['top10']==int(k in target) and all(v[f]==int(k in b) for f,b in zip(flags,bt)),k+' top flags');need(all(isinstance(v[f],(int,float)) and 0<=v[f]<=1 for f in ['weight_frequency','threshold_frequency']),k+' frequency range');need(bool(v['zone_id'])==(k in target),k+' zone membership')
                        if v['zone_id']:groups[v['zone_id']].append(k)
                    zz=rows(db,zt,['zone_id','n_cells','area_m2','mean_score','mean_weight_freq','mean_threshold_freq','small_flag']+['mean_contribution_'+f for f in FIELDS]);need(zz.keys()==groups.keys(),'Zone IDs mismatch')
                    for zid,ks in groups.items():
                        v=zz[zid];area=sum(lib[k]['grid_area_m2'] for k in ks);need(v['n_cells']==len(ks) and v['small_flag']==int(area<50000),'Zone count/flag');close_enough(v['area_m2'],area,'Zone area');
                        for zf,rf in [('mean_score','default_score'),('mean_weight_freq','weight_frequency'),('mean_threshold_freq','threshold_frequency')]:close_enough(v[zf],sum(lib[k]['grid_area_m2']*rr[k][rf] for k in ks)/area,'Zone '+zf)
                        close_enough(sum(v['mean_contribution_'+f] for f in FIELDS),v['mean_score'],'Zone contributions')
                    br={v['baseline']:v for v in bc if v['scenario']==sid};need(set(br)=={'population_density','target_density','contact_only'},'Baseline names');
                    for label,b in zip(['population_density','target_density','contact_only'],bt):
                        v=br[label];common=len(target&b);need(int(v['common_n'])==common and int(v['top_n'])==count,'Baseline CSV mismatch');close_enough(float(v['overlap_fraction']),common/count,'Baseline overlap')
                    sr=[v for v in sens if v['scenario']==sid];need(Counter(v['test_type'] for v in sr)=={'joint_weights':27,'one_weight':6,'threshold':10},'Sensitivity counts');need(all(0<=float(v['top_overlap'])<=1 for v in sr),'Sensitivity range')
                    zr=[v for v in zc if v['scenario']==sid];need(len(zr)==len(zz) and {v['zone_id'] for v in zr}==set(zz),'Zone CSV keys')
                    for v in zr:close_enough(float(v['area_m2']),zz[v['zone_id']]['area_m2'],'Zone CSV area')
                    report[sid]={'top_cells':count,'zones':len(zz),'target_overlap':len(target&bt[1]),'selected_area_m2':sum(v['area_m2'] for v in zz.values())}
            return report
        run(f'{r}m robustness, baselines and zones consistency',validation)
    for rel in ['02_data_processed/ww_lisboa_base.gpkg','02_data_processed/ww_lisboa_osm_tm06.gpkg','02_data_processed/ww_lisboa_functional.gpkg','09_qgis/wherewhy_lisboa_v01.qgz','08_documentation/qa_indicator_library_v01.csv','08_documentation/ww_functional_taxonomy_v01.csv','08_documentation/data_catalogue.csv']:
        run('presence '+rel,lambda rel=rel:exists(rel))
    scripts=['reproject_osm_tm06.py','build_functional_presence_v01.py','build_functional_context_v01.py','build_mobility_accessibility_v01.py','build_territorial_morphology_v01.py','build_indicator_library_v01.py','run_territorial_assessment_v01.py','explore_assessment_weights_v02.py','validate_assessment_demo_v01.py','territory_profile_v01.py','inspect_model_files_v01.py','wherewhy_workspace_v01.py','campaign_store_v01.py','campaign_editor_v01.py']
    for name in scripts:
        def codecheck():
            p=root/'07_scripts'/name;compile(p.read_bytes(),str(p),'exec');return {'path':str(p.relative_to(root)),'sha256':digest(p)}
        run('script '+name,codecheck)
    def profile_check():
        p=ind/'territory_profile_v01.json';profile=readjson(p);need(profile['study_area']=='Lisboa' and profile['indicator_count']==337,'Unexpected Lisbon profile')
        verify=runpy.run_path(str(root/'07_scripts'/'territory_profile_v01.py'))['select_grid'];out={}
        for r,n in [(125,6648),(250,1728)]:
            x=verify(root,{'study_area':'Lisboa','resolution_m':r});need(x['grid']['cell_count']==n and x['grid']['crs']=='EPSG:3763','Unexpected grid metadata');out[str(r)]=x['grid']
        return {'profile_sha256':digest(p),'grids':out}
    run('territorial profile — registered grid contents',profile_check)
    report={'scope':'MVC 0.1 candidate: Lisbon modality A demo; read-only stored-value audit','timestamp_utc':datetime.now(timezone.utc).isoformat(),'root':str(root),'environment':environment,'checks':checks,'counts':dict(Counter(v['status'] for v in checks)),'limitations':['Checks stored attributes, identifiers, CRS/geometry presence, SQLite integrity and selected consistency conditions; not independent full spatial recalculation or sensitivity rerun.','Does not validate UI, external commercial efficacy, data licensing or full new-city reproducibility.','No automatic release approval; manual explorer and restore tests remain.']}
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ');out=doc/f'audit_mvc_v01_{stamp}.json';doc.mkdir(exist_ok=True,parents=True)
    with out.open('x',encoding='utf-8') as f:json.dump(report,f,indent=2,ensure_ascii=False)
    print('AUDIT COMPLETE: '+str(report['counts'])+' | '+str(out),flush=True)
    return report

def main():
    env={'python':sys.version,'platform':platform.platform(),'sqlite':sqlite3.sqlite_version}
    try:
        from qgis.core import QgsProject,Qgis,QgsApplication
        name=QgsProject.instance().fileName();need(name,'Save the main QGIS project first');root=Path(name).resolve().parent.parent;env['qgis']=Qgis.QGIS_VERSION
        try:
            from osgeo import gdal,osr
            env['gdal']=gdal.VersionInfo('--version');env['proj']=f'{osr.GetPROJVersionMajor()}.{osr.GetPROJVersionMinor()}.{osr.GetPROJVersionMicro()}'
        except Exception:pass
    except ImportError:
        need(len(sys.argv)==2,'CLI: python audit_mvc_v01.py ROOT');root=Path(sys.argv[1])
    print('START: where&why MVC candidate audit',flush=True);audit(root,env)

if not globals().get('WW_LIBRARY_MODE',False):main()
