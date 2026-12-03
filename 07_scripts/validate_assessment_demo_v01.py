"""where&why: demo v01 internal robustness and zones. QGIS console, no extra packages.
Read-only inputs; outputs separate from published assessment. Internal policy only.
"""
from pathlib import Path
from contextlib import closing
import csv, json, math, sqlite3, itertools, statistics, re, hashlib, tempfile

def need(ok,msg):
    if not ok: raise RuntimeError(msg)

def ranks(v):
    order=sorted(v,key=v.get); out={}; i=0
    while i<len(order):
        j=i+1
        while j<len(order) and v[order[j]]==v[order[i]]: j+=1
        for k in order[i:j]: out[k]=(i+j+1)/2
        i=j
    return out

def spearman(a,b):
    k=sorted(a.keys()&b.keys()); x=ranks({i:a[i] for i in k}); y=ranks({i:b[i] for i in k})
    mx=statistics.mean(x.values()); my=statistics.mean(y.values())
    d=math.sqrt(sum((x[i]-mx)**2 for i in k)*sum((y[i]-my)**2 for i in k))
    return sum((x[i]-mx)*(y[i]-my) for i in k)/d if d else None

def top(v,n): return set(sorted(v,key=lambda k:(-v[k],k))[:n])

def score(rows,w,h):
    a,p,c=w
    return {k:a*(p*min(v[0]/h[0],1)+(1-p)*min(v[1]/h[1],1))+(1-a)*(c*min(v[2]/h[2],1)+(1-c)*min(v[3]/h[3],1)) for k,v in rows.items()}

FIELDS=['pop_15_24_density_km2','pop_25_64_density_km2','poi_f_food_service_pt_r600_n','tr_f_public_transport_pt_r600_n']

def analyse(rows,total,areas,cfg,policy):
    need(cfg['briefing_id']=='demo_01_v01' and cfg['modality']=='A' and cfg['study_area']=='Lisboa','This diagnostic is specific to demo_01_v01; do not apply to a different briefing.')
    aud=cfg['audiences']; con=cfg['contact_criteria']; crit=[p['criteria'][0] for p in aud]+con
    need([p['id'] for p in aud]==['young','adult'] and all(len(p['criteria'])==1 and p['criteria'][0]['weight']==1 for p in aud) and [c['indicator'] for c in crit]==FIELDS,'Unexpected demo criteria')
    need(all(c['function']['type']=='increasing_saturation' and c['function']['low']==0 and c['function']['high']>0 and c['null_policy']=='unscored' for c in crit),'Unexpected function')
    h=[c['function']['high'] for c in crit]; p=aud[0]['weight']; c=con[0]['weight']; n=math.ceil(len(rows)*.1)
    need(policy['briefing_id']==cfg['briefing_id'],'Policy mismatch')
    groups={v['group']:v for v in policy['allowed']}; need(all(groups[g]['first']==f for g,f in [('dimensions','audience_weight'),('audiences','young'),('contact_criteria',FIELDS[2])]),'Unexpected policy groups')
    bounds=[(groups[g]['min_pct']/100,groups[g]['max_pct']/100) for g in ['dimensions','audiences','contact_criteria']]
    bases={'population_density':total,'target_density':{k:v[0] for k,v in rows.items()},'contact_only':score(rows,(0,p,c),h)}
    summary=[]; sensitivity=[]; cells={}; defaults={}; zone_sets={}
    for s in cfg['scenarios']:
        sid=s['id']; w=(s['audience_weight'],p,c); d=score(rows,w,h); defaults[sid]=d; t=top(d,n); zone_sets[sid]=t
        for label,b in bases.items():
            bt=top(b,n); summary.append([sid,label,spearman(d,b),len(t&bt),n,len(t&bt)/n,sum(areas[k] for k in t&bt)/sum(areas[k] for k in t)])
        levels=[sorted(set([lo,mid,hi])) for (lo,hi),mid in zip(bounds,w)]; need(all(lo<=mid<=hi for (lo,hi),mid in zip(bounds,w)),'Default outside policy')
        joint=list(itertools.product(*levels)); freq={k:0 for k in rows}; tfreq={k:0 for k in rows}
        def test(kind,label,ww,hh,counts=None):
            x=score(rows,ww,hh); tt=top(x,n)
            if counts is not None:
                for k in tt:counts[k]+=1
            sensitivity.append([sid,kind,label,*ww,*hh,spearman(d,x),len(t&tt)/n,sum(areas[k]*abs(x[k]-d[k]) for k in rows)/sum(areas.values()),max(abs(x[k]-d[k]) for k in rows)])
        for ww in joint:test('joint_weights','grid',ww,h,freq)
        for i,name in enumerate(['dimension','audience','contact']):
            for v in [bounds[i][0],bounds[i][1]]:
                ww=list(w);ww[i]=v;test('one_weight',name,ww,h)
        for i,k in enumerate(FIELDS):
            for f in [.8,1.2]:
                hh=h.copy();hh[i]*=f;test('threshold',k+'_'+str(f),w,hh,tfreq)
        for f in [.8,1.2]:test('threshold','all_'+str(f),w,[v*f for v in h],tfreq)
        cells[sid]={k:(d[k],int(k in t),freq[k]/len(joint),tfreq[k]/10) for k in rows}
    return summary,sensitivity,cells,defaults,zone_sets

def write_csv(path,header,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(header);w.writerows(rows)

def main():
    from qgis.core import QgsProject,QgsVectorLayer,QgsFeature,QgsField,QgsGeometry,QgsVectorFileWriter
    from qgis.PyQt.QtCore import QVariant
    from qgis.PyQt.QtWidgets import QFileDialog
    print('START: where&why demo robustness and zones',flush=True)
    project=QgsProject.instance();need(project.fileName(),'Save QGIS project first');root=Path(project.fileName()).resolve().parent.parent
    selected,_=QFileDialog.getOpenFileName(None,'Select published demo manifest',str(root/'04_models'),'JSON (*.json)')
    if not selected:return
    mp=Path(selected); manifest=json.loads(mp.read_text(encoding='utf-8'));cfg=manifest['configuration'];r=cfg['resolution_m'];bid=cfg['briefing_id'];need(r in (125,250) and bid=='demo_01_v01','Only demo v01 supported')
    tag=f'{bid}_{r}m'; pol=json.loads((root/'05_scenarios'/f'interaction_policy_{bid}.json').read_text(encoding='utf-8-sig'))
    gp=root/'04_models'/f'territorial_assessment_{tag}.gpkg';lib=root/'03_indicators/ww_lisboa_indicator_library.gpkg';name=manifest['output_layer'];need(name==f'assessment_{tag}','Manifest layer mismatch')
    layer=QgsVectorLayer(f'{gp}|layername={name}',name,'ogr');need(layer.isValid() and layer.crs().authid()=='EPSG:3763','Invalid assessment')
    rows={};areas={};geoms={};stored={s['id']:{} for s in cfg['scenarios']}; excluded=[]
    for ft in layer.getFeatures():
        k=str(ft['grid_id']);need(k not in geoms,'Duplicate cell');geoms[k]=QgsGeometry(ft.geometry());areas[k]=float(ft['grid_area_m2']);need(areas[k]>0 and abs(geoms[k].area()-areas[k])<max(.01,areas[k]*1e-7),'Geometry area mismatch')
        if str(ft['score_status'])!='scored':excluded.append(k);continue
        vals=tuple(float(ft['raw_'+f]) for f in FIELDS);need(all(math.isfinite(v) and v>=0 for v in vals),'Invalid raw value');rows[k]=vals
        for sid in stored:stored[sid][k]=float(ft['score_'+sid])
    need(len(geoms)=={125:6648,250:1728}[r] and len(rows)>0,'Unexpected cell count')
    with closing(sqlite3.connect(lib.as_uri()+'?mode=ro',uri=True)) as db:
        raw=db.execute(f'SELECT grid_id,pop_density_km2,{",".join(FIELDS)} FROM indicator_library_grid_{r}m_v01').fetchall()
    need(len(raw)==len(geoms) and {v[0] for v in raw}==set(geoms),'Library IDs mismatch');total={v[0]:float(v[1]) for v in raw if v[0] in rows};need(all(math.isfinite(v) and v>=0 for v in total.values()),'Invalid baseline')
    for k,_,*v in raw:
        if k in rows:need(all(x is not None and math.isclose(float(x),y,rel_tol=1e-10,abs_tol=1e-9) for x,y in zip(v,rows[k])),'Published assessment raw values differ from library: '+k)
        else:need(any(x is None for x in v),'Unscored cell lacks missing raw criterion: '+k)
    sa={k:areas[k] for k in rows};summary,sens,cells,defaults,sets=analyse(rows,total,sa,cfg,pol)
    for sid,d in defaults.items():need(max(abs(v-stored[sid][k]) for k,v in d.items())<1e-9,'Stored scores differ from config')
    dest=root/'04_models'/f'validation_{tag}.gpkg';doc=root/'08_documentation';paths=[doc/f'{p}_{tag}.csv' for p in ['baseline_comparison','sensitivity','priority_zones']]+[doc/f'validation_manifest_{tag}.json']
    need(not any(p.exists() for p in [dest]+paths),'Outputs exist; preserve before rerun')
    def make_layer(n,fields):
        l=QgsVectorLayer('MultiPolygon?crs=EPSG:3763',n,'memory');need(l.dataProvider().addAttributes([QgsField(k,t) for k,t in fields]),'Fields failed');l.updateFields();return l
    def add(l,g,attrs):
        f=QgsFeature(l.fields());g=QgsGeometry(g);g.convertToMultiType();f.setGeometry(g);f.setAttributes(attrs);need(l.dataProvider().addFeatures([f])[0],'Add failed')
    def xy(k):
        m=re.fullmatch(r'g(125|250)_(-?\d+)_(-?\d+)',k);need(m and int(m[1])==r,'Bad grid ID');return int(m[2]),int(m[3])
    byxy={xy(k):k for k in geoms};need(len(byxy)==len(geoms),'Duplicate coordinates');zone_rows=[];layers=[]
    for sid,t in sets.items():
        cl=make_layer('robustness_'+sid,[('grid_id',QVariant.String),('default_score',QVariant.Double),('top10',QVariant.Int),('weight_frequency',QVariant.Double),('threshold_frequency',QVariant.Double),('zone_id',QVariant.String),('baseline_population_top10',QVariant.Int),('baseline_target_top10',QVariant.Int),('baseline_contact_top10',QVariant.Int)])
        zl=make_layer('zones_'+sid,[('zone_id',QVariant.String),('n_cells',QVariant.Int),('area_m2',QVariant.Double),('mean_score',QVariant.Double),('mean_weight_freq',QVariant.Double),('mean_threshold_freq',QVariant.Double),('small_flag',QVariant.Int),('mean_af',QVariant.Double),('mean_co',QVariant.Double)]+[('mean_raw_'+f,QVariant.Double) for f in FIELDS]+[('mean_contribution_'+f,QVariant.Double) for f in FIELDS])
        remaining=set(t);components=[]
        while remaining:
            seed=min(remaining);remaining.remove(seed);comp=[seed];stack=[seed]
            while stack:
                k=stack.pop();x,y=xy(k)
                for q in [(x+r,y),(x-r,y),(x,y+r),(x,y-r)]:
                    j=byxy.get(q)
                    if j in remaining and geoms[k].intersection(geoms[j]).length()>0.01:
                        remaining.remove(j);comp.append(j);stack.append(j)
            components.append(comp)
        def avg(comp,index):return sum(areas[k]*cells[sid][k][index] for k in comp)/sum(areas[k] for k in comp)
        components.sort(key=lambda c:(-avg(c,0),min(c)));zone_ids={}
        aweight=next(s['audience_weight'] for s in cfg['scenarios'] if s['id']==sid);p=cfg['audiences'][0]['weight'];c=cfg['contact_criteria'][0]['weight'];h=[v['criteria'][0]['function']['high'] for v in cfg['audiences']]+[v['function']['high'] for v in cfg['contact_criteria']]
        eff=[aweight*p,aweight*(1-p),(1-aweight)*c,(1-aweight)*(1-c)]
        n=len(t);bt=[top(total,n),top({k:v[0] for k,v in rows.items()},n),top(score(rows,(0,p,c),h),n)]
        for i,comp in enumerate(components,1):
            zid=f'Z{i:03d}';a=sum(areas[k] for k in comp);g=QgsGeometry.unaryUnion([geoms[k] for k in comp]);need(not g.isEmpty() and abs(g.area()-a)<max(.1,a*1e-7),'Zone union area mismatch')
            rawmeans=[sum(areas[k]*rows[k][i] for k in comp)/a for i in range(4)]; umeans=[sum(areas[k]*min(rows[k][i]/h[i],1) for k in comp)/a for i in range(4)]; contributions=[u*w for u,w in zip(umeans,eff)];need(abs(sum(contributions)-avg(comp,0))<1e-9,'Zone contribution mismatch')
            attrs=[zid,len(comp),a,avg(comp,0),avg(comp,2),avg(comp,3),int(a<50000),p*umeans[0]+(1-p)*umeans[1],c*umeans[2]+(1-c)*umeans[3],*rawmeans,*contributions];add(zl,g,attrs);zone_rows.append([sid]+attrs)
            for k in comp:zone_ids[k]=zid
        for k,g in geoms.items():
            v=cells[sid].get(k,(None,None,None,None));add(cl,g,[k,*v,zone_ids.get(k),*([int(k in b) for b in bt] if k in rows else [None]*3)])
        need(len(zone_ids)==len(t),'Zone coverage mismatch');cl.updateExtents();zl.updateExtents();layers.extend([cl,zl]);print(f'{sid}: {len(t)} top cells; {len(components)} zones',flush=True)
    with tempfile.TemporaryDirectory(prefix='ww_validation_',dir=str(dest.parent),ignore_cleanup_errors=True) as tmp:
        tmp=Path(tmp);stage=tmp/dest.name
        for i,l in enumerate(layers):
            opt=QgsVectorFileWriter.SaveVectorOptions();opt.driverName='GPKG';opt.layerName=l.name();opt.fileEncoding='UTF-8';opt.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer if i else QgsVectorFileWriter.CreateOrOverwriteFile
            result=QgsVectorFileWriter.writeAsVectorFormatV3(l,str(stage),project.transformContext(),opt);need(result[0]==QgsVectorFileWriter.NoError,'Write failed '+str(result))
        with closing(sqlite3.connect(stage.as_uri()+'?mode=ro',uri=True)) as db:
            for l in layers:need(db.execute(f'SELECT count(*) FROM "{l.name()}"').fetchone()[0]==l.featureCount(),'Persisted count mismatch')
            with dest.open('xb'):pass
            try:
                with closing(sqlite3.connect(dest)) as out:db.backup(out);need(out.execute('PRAGMA quick_check').fetchall()==[('ok',)],'Integrity failed')
            except Exception:dest.unlink(missing_ok=True);raise
    write_csv(paths[0],['scenario','baseline','spearman','common_n','top_n','overlap_fraction','default_area_overlap_fraction'],summary)
    write_csv(paths[1],['scenario','test_type','parameter','af_weight','young_weight','food_weight',*['high_'+f for f in FIELDS],'spearman','top_overlap','area_weighted_mae','max_abs_delta'],sens)
    write_csv(paths[2],['scenario','zone_id','n_cells','area_m2','mean_score','mean_weight_freq','mean_threshold_freq','small_flag','mean_af','mean_co',*['mean_raw_'+f for f in FIELDS],*['mean_contribution_'+f for f in FIELDS]],zone_rows)
    paths[3].write_text(json.dumps({'assessment_manifest_sha256':hashlib.sha256(mp.read_bytes()).hexdigest(),'policy':pol,'top_fraction':.1,'threshold_factors':[.8,1.2],'small_zone_flag_m2':50000,'scored_n':len(rows),'unscored_n':len(excluded),'notes':'Exploratory; no efficacy or feasibility validation. Top ties by grid_id. Frequency is fraction of designed tests, not probability.'},indent=2),encoding='utf-8')
    print('SUCCESS: '+str(dest)+'; baseline, sensitivity, zones and validation manifest saved.',flush=True)

main()
